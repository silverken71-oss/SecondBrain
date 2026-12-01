"""External ICS feeds (e.g. professional calendar) fetched with httpx."""
from __future__ import annotations

import logging
from datetime import date, datetime, time, timedelta
from typing import Callable
from urllib.parse import urlparse

import httpx
import icalendar
from dateutil import rrule

from ..timeutil import TZ, to_iso
from .base import ConnectorError

log = logging.getLogger("secondbrain.ics")


def _fetch(url: str) -> str:
    r = httpx.get(url, timeout=15, follow_redirects=True)
    r.raise_for_status()
    return r.text


def _as_dt(v) -> datetime:
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=TZ)
    return datetime.combine(v, time.min, TZ)


class IcsCalendarStore:
    def __init__(self, urls: list[str], fetch: Callable[[str], str] = _fetch, label: str = "ICS"):
        self._urls = urls
        self._fetch = fetch
        self._label = label

    def list_events(self, start, end) -> list[dict]:
        s, e = _as_dt(start), _as_dt(end)
        if not isinstance(end, datetime):
            e = datetime.combine(end, time.max, TZ)
        out: list[dict] = []
        for url in self._urls:
            host = urlparse(url).hostname or "ics"
            try:
                cal = icalendar.Calendar.from_ical(self._fetch(url))
            except Exception as exc:
                log.warning("ICS %s illisible: %s", host, type(exc).__name__)
                raise ConnectorError("Un agenda ICS externe est injoignable.") from exc
            cal_name = str(cal.get("X-WR-CALNAME", "")) or self._label
            for comp in cal.walk("VEVENT"):
                for st, en in self._occurrences(comp, s, e):
                    out.append({
                        "id": f"{comp.get('UID')}@{to_iso(st)}",
                        "title": str(comp.get("SUMMARY", "")),
                        "start": to_iso(st) if isinstance(comp["DTSTART"].dt, datetime) else to_iso(st.date()),
                        "end": to_iso(en) if isinstance(comp["DTSTART"].dt, datetime) else to_iso(en.date()),
                        "calendar": cal_name,
                        "location": str(comp.get("LOCATION", "")) or None,
                    })
        return sorted(out, key=lambda x: x["start"])

    @staticmethod
    def _occurrences(comp, s: datetime, e: datetime):
        st = _as_dt(comp["DTSTART"].dt)
        en = _as_dt(comp["DTEND"].dt) if comp.get("DTEND") else st
        dur = en - st
        rule = comp.get("RRULE")
        if not rule:
            if st <= e and en >= s:
                yield st, en
            return
        try:
            text = rule.to_ical().decode()
            rr = rrule.rrulestr("RRULE:" + text, dtstart=st)
            for occ in rr.between(s - dur, e, inc=True):
                yield occ, occ + dur
        except Exception as exc:  # malformed RRULE: skip the series
            log.warning("RRULE ignorée: %s", type(exc).__name__)


class CompositeCalendar:
    """Merge several CalendarStore. A failing source raises after others succeeded? No:
    errors are collected and re-raised only if every source failed."""

    def __init__(self, stores: list):
        self._stores = stores
        self.last_errors: list[str] = []

    def list_events(self, start, end) -> list[dict]:
        events: list[dict] = []
        self.last_errors = []
        for st in self._stores:
            try:
                events.extend(st.list_events(start, end))
            except ConnectorError as exc:
                self.last_errors.append(str(exc))
        if self.last_errors and len(self.last_errors) == len(self._stores):
            raise ConnectorError(" ".join(self.last_errors))
        return sorted(events, key=lambda x: x["start"] or "")

    def add_event(self, *args, **kwargs) -> dict:
        for st in self._stores:
            if hasattr(st, "add_event"):
                return st.add_event(*args, **kwargs)
        raise ConnectorError("L'agenda n'accepte pas l'ajout de rendez-vous (CalDAV non configuré).")
