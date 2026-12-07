import asyncio
import hashlib
import hmac
import logging
import re
import sqlite3
import time
from collections import OrderedDict, defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from langchain_core.messages import ToolMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph.state import CompiledStateGraph
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app import calendar_service
from app.agent import build_graph, reply
from app.config import KNOWLEDGE, TZ, save_knowledge, settings
from app.whatsapp_client import WhatsAppClient

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

UNSUPPORTED_REPLY = (
    "Sorry, mata text messages witharai kiyawanna puluwan. Karunakarala oyage prashne type karala "
    "ewanna. / Sorry, I can only read text messages. Please type your question."
)
MAX_SEEN_IDS = 10_000
# Per client IP: the chat endpoint is public and every message spends LLM quota.
CHAT_LIMIT, CHAT_WINDOW_SECONDS = 20, 600
LEAD_LIMIT, LEAD_WINDOW_SECONDS = 5, 3600

TOOL_LABELS = {
    "get_current_datetime": "Checked today's date",
    "search_business_faq": "Searched business info",
    "check_calendar_availability": f"Checked {calendar_service.BACKEND_LABEL}",
    "book_appointment": "Booking",
    "cancel_or_reschedule_appointment": "Updated booking",
}
RESULT_LABELS = {
    "BOOKED": "Booked slot",
    "CANCELLED": "Cancelled booking",
    "RESCHEDULED": "Rescheduled booking",
    "SLOT_TAKEN": "Slot taken - offered alternatives",
    "CALENDAR_ERROR": "Calendar unavailable",
    "NO_BOOKING": "No booking found",
    "MULTIPLE_BOOKINGS": "Found several bookings",
}


def _fallback_reply() -> str:
    return (
        "Sorry, mata podi technical issue ekak. Karunakarala tikak welawakin aye message karanna, "
        f"nathnam {KNOWLEDGE['business']['phone']} ta call karanna. 🙏"
    )


# --- WhatsApp webhook payloads ---


class TextBody(BaseModel):
    body: str


class InboundMessage(BaseModel):
    id: str
    from_: str = Field(alias="from")
    type: str
    text: TextBody | None = None


class ChangeValue(BaseModel):
    # Status updates (sent/delivered/read) arrive under "statuses", which validation drops.
    messages: list[InboundMessage] = []


class Change(BaseModel):
    value: ChangeValue


class Entry(BaseModel):
    changes: list[Change] = []


class WebhookPayload(BaseModel):
    object: str
    entry: list[Entry] = []


# --- Web API payloads ---


class ChatRequest(BaseModel):
    session_id: str = Field(pattern=r"^[A-Za-z0-9_-]{8,64}$")
    message: str = Field(min_length=1, max_length=1000)


class ToolBadge(BaseModel):
    tool: str
    label: str


class ChatResponse(BaseModel):
    reply: str
    tools: list[ToolBadge]


class LeadRequest(BaseModel):
    business_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(pattern=r"^\+?[0-9 ()-]{9,20}$")
    industry: Literal["Dental / Medical Clinic", "Salon / Spa", "Service Centre", "Other"]


HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"


class Hours(BaseModel):
    open: str = Field(pattern=HHMM)
    close: str = Field(pattern=HHMM)

    @model_validator(mode="after")
    def open_before_close(self) -> "Hours":
        if self.open >= self.close:
            raise ValueError("opening time must be before closing time")
        return self


class WorkingHours(BaseModel):
    monday: Hours | None
    tuesday: Hours | None
    wednesday: Hours | None
    thursday: Hours | None
    friday: Hours | None
    saturday: Hours | None
    sunday: Hours | None


class BookingRules(BaseModel):
    model_config = ConfigDict(extra="allow")
    slot_minutes: int = Field(ge=5, le=240)
    min_notice_minutes: int = Field(ge=0, le=10_080)
    working_hours: WorkingHours
    closed_dates: list[str] = []

    @field_validator("closed_dates")
    @classmethod
    def iso_dates(cls, values: list[str]) -> list[str]:
        for value in values:
            datetime.strptime(value, "%Y-%m-%d")
        return sorted(set(values))


class Business(BaseModel):
    model_config = ConfigDict(extra="allow")
    name: str = Field(min_length=2)
    phone: str = Field(min_length=5)
    address: str = Field(min_length=5)


class Service(BaseModel):
    model_config = ConfigDict(extra="allow")
    name: str = Field(min_length=2)
    price_lkr: str = Field(min_length=1)
    duration_minutes: int = Field(ge=5, le=480)


class Faq(BaseModel):
    question: str = Field(min_length=3)
    answer: str = Field(min_length=1)


class KnowledgeBase(BaseModel):
    model_config = ConfigDict(extra="allow")
    business: Business
    booking: BookingRules
    services: list[Service] = Field(min_length=1)
    faqs: list[Faq] = []


# --- App state ---

whatsapp = WhatsAppClient() if settings.whatsapp_enabled else None
templates = Jinja2Templates(directory="templates")
_seen_message_ids: OrderedDict[str, None] = OrderedDict()
# One run per conversation at a time: concurrent runs on one thread would interleave its checkpointed history.
_conversation_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
_rate_hits: defaultdict[str, deque[float]] = defaultdict(deque)


def _init_leads_table() -> None:
    with sqlite3.connect(settings.app_db_path) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                business_name TEXT NOT NULL,
                phone TEXT NOT NULL,
                industry TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    calendar_service.init_db()
    _init_leads_table()
    logger.info(
        "Calendar: %s | WhatsApp webhook: %s | LLM: %s",
        calendar_service.BACKEND_LABEL,
        "enabled" if whatsapp else "disabled",
        settings.llm_provider,
    )
    async with AsyncSqliteSaver.from_conn_string(settings.checkpoint_db_path) as checkpointer:
        app.state.graph = build_graph(checkpointer)
        yield
    if whatsapp:
        await whatsapp.aclose()


app = FastAPI(title=settings.brand_name, lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")


def _is_duplicate(message_id: str) -> bool:
    if message_id in _seen_message_ids:
        return True
    _seen_message_ids[message_id] = None
    if len(_seen_message_ids) > MAX_SEEN_IDS:
        _seen_message_ids.popitem(last=False)
    return False


def _rate_limited(key: str, limit: int, window_seconds: int) -> bool:
    now = time.monotonic()
    hits = _rate_hits[key]
    while hits and now - hits[0] > window_seconds:
        hits.popleft()
    if len(hits) >= limit:
        return True
    hits.append(now)
    return False


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _valid_signature(raw_body: bytes, header: str | None) -> bool:
    if not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(settings.whatsapp_app_secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.removeprefix("sha256="))


def require_admin(x_admin_password: str | None = Header(default=None)) -> None:
    if not settings.admin_password:
        raise HTTPException(status_code=503, detail="Set ADMIN_PASSWORD to enable the admin panel.")
    if not x_admin_password or not hmac.compare_digest(
        x_admin_password.encode(), settings.admin_password.encode()
    ):
        raise HTTPException(status_code=401, detail="Wrong password.")


def _tool_badge(message: ToolMessage) -> ToolBadge:
    prefix = re.match(r"[A-Z_]+", message.text)
    label = RESULT_LABELS.get(prefix.group() if prefix else "") or TOOL_LABELS.get(message.name, message.name)
    return ToolBadge(tool=message.name, label=label)


def _booking_row(event: dict) -> dict:
    private = event.get("extendedProperties", {}).get("private", {})
    return {
        "confirmation_id": event["id"][:8].upper(),
        "name": private.get("name") or event.get("summary", "(busy)"),
        "service": private.get("service", ""),
        "phone": private.get("phone", ""),
        "start": calendar_service.event_start(event).isoformat(),
        "duration_minutes": calendar_service.event_duration_minutes(event),
    }


# --- Pages ---


@app.get("/", response_class=HTMLResponse)
async def landing_page(request: Request):
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "brand": settings.brand_name,
            "business_name": KNOWLEDGE["business"]["name"],
            "calendar_label": calendar_service.BACKEND_LABEL,
        },
    )


@app.get("/admin", response_class=HTMLResponse)
async def admin_page(request: Request):
    return templates.TemplateResponse(request, "admin.html", {"brand": settings.brand_name})


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


# --- Web demo API ---


@app.post("/api/chat")
async def chat(body: ChatRequest, request: Request) -> ChatResponse:
    if _rate_limited(f"chat:{_client_ip(request)}", CHAT_LIMIT, CHAT_WINDOW_SECONDS):
        raise HTTPException(status_code=429, detail="Demo limit reached. Please try again in a few minutes.")
    thread_id = f"web-{body.session_id}"
    async with _conversation_locks[thread_id]:
        try:
            answer, tool_results = await reply(
                request.app.state.graph, thread_id, f"web-demo-{body.session_id[:8]}", body.message
            )
        except Exception:
            logger.exception("Web chat failed for session %s", body.session_id)
            raise HTTPException(status_code=502, detail="The assistant is unavailable right now. Please try again.")
    return ChatResponse(reply=answer or _fallback_reply(), tools=[_tool_badge(m) for m in tool_results])


@app.post("/api/leads", status_code=201)
async def create_lead(lead: LeadRequest, request: Request) -> dict:
    if _rate_limited(f"lead:{_client_ip(request)}", LEAD_LIMIT, LEAD_WINDOW_SECONDS):
        raise HTTPException(status_code=429, detail="Too many requests. Please try again later.")
    with sqlite3.connect(settings.app_db_path) as conn:
        conn.execute(
            "INSERT INTO leads (business_name, phone, industry, created_at) VALUES (?, ?, ?, ?)",
            (lead.business_name.strip(), lead.phone.strip(), lead.industry, datetime.now(TZ).isoformat()),
        )
    return {"status": "received"}


# --- Admin API ---


@app.get("/api/leads", dependencies=[Depends(require_admin)])
async def list_leads() -> list[dict]:
    with sqlite3.connect(settings.app_db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM leads ORDER BY id DESC LIMIT 500").fetchall()
    return [dict(r) for r in rows]


@app.get("/api/knowledge", dependencies=[Depends(require_admin)])
async def get_knowledge() -> dict:
    return KNOWLEDGE


@app.post("/api/knowledge", dependencies=[Depends(require_admin)])
async def update_knowledge(knowledge: KnowledgeBase) -> dict:
    data = knowledge.model_dump(mode="json")
    save_knowledge(data)
    return data


@app.get("/api/bookings", dependencies=[Depends(require_admin)])
async def list_bookings() -> dict:
    try:
        events = await asyncio.to_thread(calendar_service.upcoming_events)
    except Exception:
        logger.exception("Listing bookings failed")
        raise HTTPException(status_code=502, detail=f"Could not read {calendar_service.BACKEND_LABEL}.")
    return {"source": calendar_service.BACKEND_LABEL, "bookings": [_booking_row(e) for e in events]}


# --- WhatsApp Cloud API webhook ---


async def handle_message(graph: CompiledStateGraph, message: InboundMessage) -> None:
    phone = message.from_
    async with _conversation_locks[phone]:
        try:
            await whatsapp.mark_as_read(message.id)
            if message.type != "text" or message.text is None:
                await whatsapp.send_text(phone, UNSUPPORTED_REPLY)
                return
            answer, _ = await reply(graph, phone, f"+{phone}", message.text.body)
            await whatsapp.send_text(phone, answer or _fallback_reply())
        except Exception:
            logger.exception("Failed to handle message %s from %s", message.id, phone)
            await whatsapp.send_text(phone, _fallback_reply())


@app.get("/webhook")
async def verify_webhook(
    mode: str = Query(alias="hub.mode"),
    token: str = Query(alias="hub.verify_token"),
    challenge: str = Query(alias="hub.challenge"),
) -> PlainTextResponse:
    if (
        whatsapp
        and mode == "subscribe"
        and hmac.compare_digest(token.encode(), settings.whatsapp_verify_token.encode())
    ):
        return PlainTextResponse(challenge)
    raise HTTPException(status_code=403, detail="Verification failed")


@app.post("/webhook")
async def receive_webhook(request: Request, background_tasks: BackgroundTasks) -> dict:
    if not whatsapp:
        raise HTTPException(status_code=503, detail="WhatsApp is not configured.")
    raw_body = await request.body()
    if not _valid_signature(raw_body, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=403, detail="Invalid signature")

    payload = WebhookPayload.model_validate_json(raw_body)
    for entry in payload.entry:
        for change in entry.changes:
            for message in change.value.messages:
                if _is_duplicate(message.id):
                    logger.info("Skipping duplicate message %s", message.id)
                    continue
                background_tasks.add_task(handle_message, request.app.state.graph, message)
    return {"status": "ok"}
