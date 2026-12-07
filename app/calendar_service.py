"""Appointment storage: Google Calendar when credentials are configured, otherwise a local SQLite
demo calendar. Both backends return events in Google's shape so callers never branch."""

import json
import sqlite3
import threading
import uuid
from datetime import date, datetime, time, timedelta
from functools import lru_cache
from pathlib import Path

from google.oauth2 import service_account
from googleapiclient.discovery import build

from app.config import KNOWLEDGE, TZ, settings

SCOPES = ["https://www.googleapis.com/auth/calendar"]
USE_GOOGLE = bool(settings.google_credentials_json and settings.google_calendar_id)
BACKEND_LABEL = "Google Calendar" if USE_GOOGLE else "Demo calendar"

# Serialises check-then-write so two customers cannot take the same slot in this process.
_booking_lock = threading.Lock()


class SlotUnavailableError(Exception):
    pass


def init_db() -> None:
    with _db() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS demo_appointments (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                phone TEXT NOT NULL,
                service TEXT NOT NULL,
                start TEXT NOT NULL,
                "end" TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.app_db_path)
    conn.row_factory = sqlite3.Row
    return conn


@lru_cache
def _credentials() -> service_account.Credentials:
    raw = settings.google_credentials_json.strip()
    info = json.loads(raw if raw.startswith("{") else Path(raw).read_text(encoding="utf-8"))
    return service_account.Credentials.from_service_account_info(info, scopes=SCOPES)


def _service():
    # httplib2 is not thread-safe and tools run in worker threads, so every call gets its own client.
    return build("calendar", "v3", credentials=_credentials(), cache_discovery=False)


def _parse_time(value: dict) -> datetime:
    if "dateTime" in value:
        return datetime.fromisoformat(value["dateTime"]).astimezone(TZ)
    return datetime.combine(date.fromisoformat(value["date"]), time.min, TZ)


def _demo_event(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "summary": f"{row['service']} - {row['name']}",
        "start": {"dateTime": row["start"]},
        "end": {"dateTime": row["end"]},
        "extendedProperties": {
            "private": {"phone": row["phone"], "service": row["service"], "name": row["name"]}
        },
    }


def _working_window(day: date) -> tuple[datetime, datetime] | None:
    booking = KNOWLEDGE["booking"]
    if day.isoformat() in booking["closed_dates"]:
        return None
    hours = booking["working_hours"][day.strftime("%A").lower()]
    if hours is None:
        return None
    return (
        datetime.combine(day, time.fromisoformat(hours["open"]), TZ),
        datetime.combine(day, time.fromisoformat(hours["close"]), TZ),
    )


def _busy_intervals(
    start: datetime, end: datetime, ignore_event_id: str | None
) -> list[tuple[datetime, datetime]]:
    if not USE_GOOGLE:
        # Stored timestamps share one offset and format, so string comparison orders them correctly.
        with _db() as conn:
            rows = conn.execute(
                'SELECT id, start, "end" FROM demo_appointments WHERE start < ? AND "end" > ?',
                (end.isoformat(), start.isoformat()),
            ).fetchall()
        return [
            (datetime.fromisoformat(r["start"]), datetime.fromisoformat(r["end"]))
            for r in rows
            if r["id"] != ignore_event_id
        ]

    events = (
        _service()
        .events()
        .list(
            calendarId=settings.google_calendar_id,
            timeMin=start.isoformat(),
            timeMax=end.isoformat(),
            singleEvents=True,
            orderBy="startTime",
            maxResults=250,
        )
        .execute()
        .get("items", [])
    )
    return [
        (_parse_time(event["start"]), _parse_time(event["end"]))
        for event in events
        if event["id"] != ignore_event_id and event.get("transparency") != "transparent"
    ]


def available_slots(
    day: date, duration_minutes: int, ignore_event_id: str | None = None
) -> list[datetime]:
    window = _working_window(day)
    if window is None:
        return []
    open_at, close_at = window
    busy = _busy_intervals(open_at, close_at, ignore_event_id)
    step = timedelta(minutes=KNOWLEDGE["booking"]["slot_minutes"])
    length = timedelta(minutes=duration_minutes)
    earliest = datetime.now(TZ) + timedelta(minutes=KNOWLEDGE["booking"]["min_notice_minutes"])

    slots = []
    start = open_at
    while start + length <= close_at:
        end = start + length
        if start >= earliest and not any(b_start < end and start < b_end for b_start, b_end in busy):
            slots.append(start)
        start += step
    return slots


def create_event(
    name: str, phone: str, service: str, start: datetime, duration_minutes: int
) -> dict:
    # Google accepts base32hex ids; uuid hex is a subset, and owning the id gives a stable confirmation code.
    event_id = uuid.uuid4().hex
    end = start + timedelta(minutes=duration_minutes)
    with _booking_lock:
        if start not in available_slots(start.date(), duration_minutes):
            raise SlotUnavailableError
        if not USE_GOOGLE:
            with _db() as conn:
                conn.execute(
                    'INSERT INTO demo_appointments (id, name, phone, service, start, "end", created_at) '
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (event_id, name, phone, service, start.isoformat(), end.isoformat(),
                     datetime.now(TZ).isoformat()),
                )
                row = conn.execute("SELECT * FROM demo_appointments WHERE id = ?", (event_id,)).fetchone()
            return _demo_event(row)

        body = {
            "id": event_id,
            "summary": f"{service} - {name}",
            "description": f"Customer: {name}\nPhone: {phone}\nService: {service}\nBooked via {settings.brand_name}",
            "extendedProperties": {"private": {"phone": phone, "service": service, "name": name}},
            "start": {"dateTime": start.isoformat(), "timeZone": settings.timezone},
            "end": {"dateTime": end.isoformat(), "timeZone": settings.timezone},
        }
        return (
            _service()
            .events()
            .insert(calendarId=settings.google_calendar_id, body=body)
            .execute()
        )


def upcoming_events(phone: str | None = None) -> list[dict]:
    """Future appointments, oldest first; only this customer's when phone is given."""
    now = datetime.now(TZ).isoformat()
    if not USE_GOOGLE:
        query = 'SELECT * FROM demo_appointments WHERE "end" > ?'
        params: tuple = (now,)
        if phone is not None:
            query += " AND phone = ?"
            params += (phone,)
        with _db() as conn:
            rows = conn.execute(query + " ORDER BY start LIMIT 200", params).fetchall()
        return [_demo_event(r) for r in rows]

    filters = {"privateExtendedProperty": f"phone={phone}"} if phone is not None else {}
    return (
        _service()
        .events()
        .list(
            calendarId=settings.google_calendar_id,
            timeMin=now,
            singleEvents=True,
            orderBy="startTime",
            maxResults=200,
            **filters,
        )
        .execute()
        .get("items", [])
    )


def event_start(event: dict) -> datetime:
    return _parse_time(event["start"])


def event_duration_minutes(event: dict) -> int:
    duration = _parse_time(event["end"]) - _parse_time(event["start"])
    return int(duration.total_seconds() // 60)


def delete_event(event_id: str) -> None:
    if not USE_GOOGLE:
        with _db() as conn:
            conn.execute("DELETE FROM demo_appointments WHERE id = ?", (event_id,))
        return
    _service().events().delete(calendarId=settings.google_calendar_id, eventId=event_id).execute()


def move_event(event: dict, new_start: datetime) -> dict:
    duration_minutes = event_duration_minutes(event)
    new_end = new_start + timedelta(minutes=duration_minutes)
    with _booking_lock:
        if new_start not in available_slots(new_start.date(), duration_minutes, event["id"]):
            raise SlotUnavailableError
        if not USE_GOOGLE:
            with _db() as conn:
                conn.execute(
                    'UPDATE demo_appointments SET start = ?, "end" = ? WHERE id = ?',
                    (new_start.isoformat(), new_end.isoformat(), event["id"]),
                )
            return {**event, "start": {"dateTime": new_start.isoformat()}, "end": {"dateTime": new_end.isoformat()}}
        return (
            _service()
            .events()
            .patch(
                calendarId=settings.google_calendar_id,
                eventId=event["id"],
                body={
                    "start": {"dateTime": new_start.isoformat(), "timeZone": settings.timezone},
                    "end": {"dateTime": new_end.isoformat(), "timeZone": settings.timezone},
                },
            )
            .execute()
        )
