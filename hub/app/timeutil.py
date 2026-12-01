"""Time helpers: everything is expressed in Europe/Paris."""
from __future__ import annotations

from datetime import date, datetime, time
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Paris")


def now_paris() -> datetime:
    return datetime.now(TZ)


def to_iso(value: date | datetime | None) -> str | None:
    """ISO string for a date (all-day) or a datetime (seconds precision, Paris tz)."""
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=TZ)
        return value.astimezone(TZ).isoformat(timespec="seconds")
    return value.isoformat()


def parse_iso(value: str | None) -> date | datetime | None:
    """Inverse of to_iso. Returns a date for 'YYYY-MM-DD', else an aware datetime."""
    if not value:
        return None
    if len(value) == 10:
        return date.fromisoformat(value)
    dt = datetime.fromisoformat(value)
    return dt if dt.tzinfo else dt.replace(tzinfo=TZ)


def as_date(value: str | date | datetime | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, str):
        value = parse_iso(value)
    if isinstance(value, datetime):
        return value.astimezone(TZ).date()
    return value


def day_bounds(d: date) -> tuple[datetime, datetime]:
    return (datetime.combine(d, time.min, TZ), datetime.combine(d, time.max, TZ))
