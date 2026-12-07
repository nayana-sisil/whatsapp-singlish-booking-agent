import json
import logging
import re
from datetime import date, datetime, timedelta
from typing import Literal

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from app import calendar_service
from app.calendar_service import SlotUnavailableError
from app.config import KNOWLEDGE, TZ

logger = logging.getLogger(__name__)

def _calendar_error() -> str:
    return (
        "CALENDAR_ERROR: The booking system could not be reached. Apologise politely, do not "
        "confirm or promise any slot, and ask the customer to try again in a few minutes or call "
        f"{KNOWLEDGE['business']['phone']}."
    )


def _fmt(dt: datetime) -> str:
    return dt.strftime("%A %d %B %Y, %I:%M %p")


def _parse_start(iso: str) -> datetime:
    dt = datetime.fromisoformat(iso)
    return dt.replace(tzinfo=TZ) if dt.tzinfo is None else dt.astimezone(TZ)


def _customer_phone(config: RunnableConfig) -> str:
    # Set by the server from the sender's identity, never by the model, so a customer can only act on their own bookings.
    return config["configurable"]["customer_phone"]


def _confirmation_id(event: dict) -> str:
    return event["id"][:8].upper()


def _slot_list(slots: list[datetime]) -> str:
    return "\n".join(f"- {_fmt(s)} (start_datetime_iso: {s.isoformat()})" for s in slots)


def _closest_slots(
    target: datetime, duration_minutes: int, ignore_event_id: str | None = None
) -> list[datetime]:
    for offset in range(7):
        day = target.date() + timedelta(days=offset)
        slots = calendar_service.available_slots(day, duration_minutes, ignore_event_id)
        if slots:
            return sorted(slots, key=lambda s: abs(s - target))[:3]
    return []


def _slot_taken_message(
    target: datetime, duration_minutes: int, ignore_event_id: str | None = None
) -> str:
    alternatives = _closest_slots(target, duration_minutes, ignore_event_id)
    if not alternatives:
        return (
            f"SLOT_TAKEN: {_fmt(target)} is not available and there are no free slots in the next "
            "7 days. Apologise politely and suggest calling the clinic."
        )
    return (
        f"SLOT_TAKEN: {_fmt(target)} is not available (already booked, outside working hours, or "
        "too soon). Apologise politely and offer these closest free slots:\n" + _slot_list(alternatives)
    )


def _faq_chunks() -> list[tuple[str, str]]:
    chunks = []
    for section, content in KNOWLEDGE.items():
        if section == "booking":
            continue
        items = content if isinstance(content, list) else [content]
        for item in items:
            chunks.append((section, json.dumps(item, ensure_ascii=False)))
    return chunks



class FaqQuery(BaseModel):
    query: str = Field(
        description="Search keywords in English, even if the customer wrote Singlish or Sinhala "
        "(e.g. 'ganan kohomada' -> 'price', 'kiyatada open' -> 'opening hours')."
    )


class AvailabilityQuery(BaseModel):
    date_str: str = Field(description="Date to check, in YYYY-MM-DD format (Asia/Colombo).")
    duration_minutes: int = Field(
        default=30,
        description="Length of the service in minutes (30 or 60), taken from the service's duration_minutes.",
    )


class BookingRequest(BaseModel):
    patient_name: str = Field(description="Customer's full name as they gave it.")
    service_type: str = Field(description="Service name exactly as listed in the knowledge base.")
    start_datetime_iso: str = Field(
        description="Start time as an ISO 8601 string from check_calendar_availability, e.g. 2026-12-07T10:30:00+05:30."
    )
    duration_minutes: int = Field(description="Service length in minutes from the knowledge base.")


class ChangeRequest(BaseModel):
    action: Literal["cancel", "reschedule"]
    new_start_datetime_iso: str | None = Field(
        default=None,
        description="Required for reschedule: new start time as an ISO 8601 string from check_calendar_availability.",
    )
    confirmation_id: str | None = Field(
        default=None,
        description="Confirmation ID of the booking to change. Needed only when the customer has more than one upcoming booking.",
    )


@tool
def get_current_datetime() -> str:
    """Get the current date, weekday and time in Colombo. Call this before resolving any relative
    date such as today/ada, tomorrow/heta, day after tomorrow/anidda, this evening/ada hawasa, or next week."""
    now = datetime.now(TZ)
    tomorrow = now + timedelta(days=1)
    day_after = now + timedelta(days=2)
    return (
        f"Now in Colombo: {_fmt(now)} ({now.isoformat(timespec='minutes')}).\n"
        f"Tomorrow (heta): {tomorrow:%A %Y-%m-%d}.\n"
        f"Day after tomorrow (anidda): {day_after:%A %Y-%m-%d}."
    )


@tool(args_schema=FaqQuery)
def search_business_faq(query: str) -> str:
    """Search the clinic's knowledge base: services, LKR prices, durations, opening hours,
    doctor schedules, location, parking, payment methods and policies."""
    words = {w for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) > 2}
    scored = []
    chunks = _faq_chunks()
    for section, text in chunks:
        haystack = f"{section} {text}".lower()
        score = sum(1 for w in words if w in haystack)
        if score:
            scored.append((score, section, text))
    if not scored:
        return "No direct match. Full knowledge base:\n" + "\n".join(f"[{s}] {t}" for s, t in chunks)
    scored.sort(key=lambda item: item[0], reverse=True)
    return "\n".join(f"[{section}] {text}" for _, section, text in scored[:6])


@tool(args_schema=AvailabilityQuery)
def check_calendar_availability(date_str: str, duration_minutes: int = 30) -> str:
    """List the free appointment slots on a date. Always call this before offering any time to the customer."""
    day = date.fromisoformat(date_str)
    if day < datetime.now(TZ).date():
        return f"{day:%A %d %B %Y} is in the past. Ask the customer for a future date."
    try:
        slots = calendar_service.available_slots(day, duration_minutes)
    except Exception:
        logger.exception("Calendar availability lookup failed for %s", date_str)
        return _calendar_error()
    if not slots:
        return (
            f"No free {duration_minutes}-minute slots on {day:%A %d %B %Y} (closed or fully booked). "
            "Offer to check the next working day."
        )
    return f"Free {duration_minutes}-minute slots on {day:%A %d %B %Y}:\n" + _slot_list(slots)


@tool(args_schema=BookingRequest)
def book_appointment(
    patient_name: str,
    service_type: str,
    start_datetime_iso: str,
    duration_minutes: int,
    config: RunnableConfig,
) -> str:
    """Book an appointment for the customer on this WhatsApp number. Call only after the customer
    has given their name, chosen a service, and explicitly confirmed the date and time."""
    start = _parse_start(start_datetime_iso)
    try:
        event = calendar_service.create_event(
            patient_name, _customer_phone(config), service_type, start, duration_minutes
        )
    except SlotUnavailableError:
        return _slot_taken_message(start, duration_minutes)
    except Exception:
        logger.exception("Booking failed for %s", start_datetime_iso)
        return _calendar_error()
    return (
        f"BOOKED. Confirmation ID: {_confirmation_id(event)}\n"
        f"Name: {patient_name}\nService: {service_type}\n"
        f"When: {_fmt(start)} ({duration_minutes} min)\n"
        f"Address: {KNOWLEDGE['business']['address']}"
    )


@tool(args_schema=ChangeRequest)
def cancel_or_reschedule_appointment(
    action: Literal["cancel", "reschedule"],
    config: RunnableConfig,
    new_start_datetime_iso: str | None = None,
    confirmation_id: str | None = None,
) -> str:
    """Cancel or reschedule an upcoming appointment booked from this WhatsApp number.
    For reschedule, check availability first and confirm the new time with the customer."""
    if action == "reschedule" and not new_start_datetime_iso:
        return "Ask the customer for the new date and time, check availability, then call again."
    try:
        events = calendar_service.upcoming_events(_customer_phone(config))
    except Exception:
        logger.exception("Looking up bookings failed")
        return _calendar_error()

    if confirmation_id:
        events = [e for e in events if _confirmation_id(e) == confirmation_id.strip().upper()]
    if not events:
        return "NO_BOOKING: No matching upcoming appointment for this WhatsApp number."
    if len(events) > 1:
        listing = "\n".join(
            f"- {_confirmation_id(e)}: {e.get('summary', '')} on {_fmt(calendar_service.event_start(e))}"
            for e in events
        )
        return f"MULTIPLE_BOOKINGS: Ask which one to {action}, then call again with its confirmation_id:\n{listing}"

    event = events[0]
    old_start = calendar_service.event_start(event)
    try:
        if action == "cancel":
            calendar_service.delete_event(event["id"])
            return f"CANCELLED: {event.get('summary', '')} on {_fmt(old_start)}."
        new_start = _parse_start(new_start_datetime_iso)
        try:
            calendar_service.move_event(event, new_start)
        except SlotUnavailableError:
            return _slot_taken_message(
                new_start, calendar_service.event_duration_minutes(event), event["id"]
            )
    except Exception:
        logger.exception("Changing booking %s failed", event["id"])
        return _calendar_error()
    return (
        f"RESCHEDULED: {event.get('summary', '')} moved from {_fmt(old_start)} to {_fmt(new_start)}. "
        f"Confirmation ID: {_confirmation_id(event)}"
    )


TOOLS = [
    get_current_datetime,
    search_business_faq,
    check_calendar_availability,
    book_appointment,
    cancel_or_reschedule_appointment,
]
