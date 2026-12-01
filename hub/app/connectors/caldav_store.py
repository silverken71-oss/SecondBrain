"""CalDAV connectors (Nextcloud or Radicale): tasks (VTODO) and calendar events (VEVENT)."""
from __future__ import annotations

import logging
import uuid
from datetime import date, datetime, time, timedelta, timezone

import icalendar

from ..family import task_who
from ..timeutil import TZ, parse_iso, to_iso
from .base import ConnectorError

log = logging.getLogger("secondbrain.caldav")

REMINDER_HOUR = 9  # alarm time for date-only reminders


def caldav_url(nextcloud_url: str = "", caldav_url: str = "") -> str:
    """Full CalDAV URL: SB_CALDAV_URL as-is (Radicale…), else Nextcloud's /remote.php/dav."""
    if caldav_url:
        return caldav_url
    return nextcloud_url.rstrip("/") + "/remote.php/dav" if nextcloud_url else ""


def make_client(url: str, user: str, password: str):
    """Build a caldav client (lazy import keeps tests offline). `url` is the full CalDAV URL."""
    import caldav

    return caldav.DAVClient(url=url, username=user, password=password)


def _py(value):
    """icalendar property -> python date/datetime/str."""
    return getattr(value, "dt", value)


def _norm_dt(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        return to_iso(v if v.tzinfo else v.replace(tzinfo=TZ))
    return to_iso(v)


def build_vtodo(title: str, due: str | None, reminder: bool, uid: str | None = None,
                categories: list[str] | None = None) -> str:
    """Serialize a VTODO (with DUE and, for reminders, a VALARM) to iCalendar text."""
    cal = icalendar.Calendar()
    cal.add("prodid", "-//SecondBrain Hub//FR")
    cal.add("version", "2.0")
    todo = icalendar.Todo()
    todo.add("uid", uid or str(uuid.uuid4()))
    todo.add("summary", title)
    todo.add("dtstamp", datetime.now(timezone.utc))
    todo.add("status", "NEEDS-ACTION")
    if categories:
        todo.add("categories", list(categories))
    due_v = parse_iso(due)
    if due_v is not None:
        todo.add("due", due_v)
    if reminder and due_v is not None:
        when = due_v if isinstance(due_v, datetime) else datetime.combine(due_v, time(REMINDER_HOUR), TZ)
        alarm = icalendar.Alarm()
        alarm.add("action", "DISPLAY")
        alarm.add("description", title)
        alarm.add("trigger", when.astimezone(timezone.utc))
        todo.add_component(alarm)
    cal.add_component(todo)
    return cal.to_ical().decode()


def _categories(comp) -> list[str]:
    raw = comp.get("CATEGORIES")
    if raw is None:
        return []
    out: list[str] = []
    for item in raw if isinstance(raw, list) else [raw]:
        cats = getattr(item, "cats", None)
        out.extend(str(c) for c in cats) if cats is not None else out.append(str(item))
    return out


def _todo_to_dict(obj, list_name: str, family: list[dict] | None = None) -> dict:
    comp = obj.icalendar_component
    d = {
        "id": str(comp.get("UID")),
        "title": str(comp.get("SUMMARY", "")),
        "due": _norm_dt(_py(comp.get("DUE"))) if comp.get("DUE") else None,
        "done": str(comp.get("STATUS", "")).upper() == "COMPLETED",
        "list": list_name,
        "categories": _categories(comp),
    }
    if list_name != "Courses":
        d["who"] = task_who(family or [], d["categories"], d["title"])
    return d


class CalDavTaskStore:
    LISTS = ("Tâches", "Courses", "Rappels")

    def __init__(self, client, family: list[dict] | None = None):
        self._client = client
        self._family = family or []

    def _calendars(self) -> dict:
        try:
            return {c.name: c for c in self._client.principal().calendars()}
        except Exception as exc:  # network/auth errors from caldav are varied
            log.warning("CalDAV indisponible: %s", type(exc).__name__)
            raise ConnectorError("Le serveur de tâches est injoignable.") from exc

    def _cal(self, list_name: str):
        cals = self._calendars()
        if list_name not in cals:
            raise ConnectorError(f"La liste « {list_name} » est introuvable sur le serveur CalDAV.")
        return cals[list_name]

    def list_lists(self) -> list[str]:
        return [n for n in self._calendars() if n in self.LISTS]

    def list_tasks(self, list_name: str) -> list[dict]:
        cal = self._cal(list_name)
        try:
            todos = cal.todos(include_completed=True)
        except Exception as exc:
            raise ConnectorError("Le serveur de tâches est injoignable.") from exc
        return [_todo_to_dict(t, list_name, self._family) for t in todos]

    def add_task(self, title, due=None, list_name="Tâches", reminder=False, who=None) -> dict:
        cal = self._cal(list_name)
        uid = str(uuid.uuid4())
        cats = [who] if who and list_name != "Courses" else []
        try:
            cal.save_todo(ical=build_vtodo(title, due, reminder, uid, cats))
        except Exception as exc:
            raise ConnectorError("Impossible d'enregistrer la tâche sur le serveur CalDAV.") from exc
        d = {"id": uid, "title": title, "due": due, "done": False, "list": list_name, "categories": cats}
        if list_name != "Courses":
            d["who"] = task_who(self._family, cats, title)
        return d

    def complete_task(self, task_id: str) -> dict:
        for name, cal in self._calendars().items():
            if name not in self.LISTS:
                continue
            for t in cal.todos(include_completed=False):
                if str(t.icalendar_component.get("UID")) == task_id:
                    t.complete()
                    d = _todo_to_dict(t, name, self._family)
                    d["done"] = True
                    return d
        raise ConnectorError("Tâche introuvable.")


class CalDavCalendarStore:
    """Events from every CalDAV calendar that is not one of the task lists."""

    def __init__(self, client):
        self._client = client

    def list_events(self, start, end) -> list[dict]:
        s = datetime.combine(start, time.min, TZ) if not isinstance(start, datetime) else start
        e = datetime.combine(end, time.max, TZ) if not isinstance(end, datetime) else end
        out: list[dict] = []
        try:
            cals = self._client.principal().calendars()
        except Exception as exc:
            raise ConnectorError("Le serveur d'agenda est injoignable.") from exc
        for cal in cals:
            if cal.name in CalDavTaskStore.LISTS:
                continue
            try:
                found = cal.search(event=True, start=s, end=e, expand=True)
            except Exception as exc:
                log.warning("Agenda %s illisible: %s", cal.name, type(exc).__name__)
                continue
            for ev in found:
                comp = ev.icalendar_component
                st = _py(comp.get("DTSTART"))
                en = _py(comp.get("DTEND")) if comp.get("DTEND") else st
                out.append({
                    "id": str(comp.get("UID")) + "@" + (_norm_dt(st) or ""),
                    "title": str(comp.get("SUMMARY", "")),
                    "start": _norm_dt(st), "end": _norm_dt(en),
                    "calendar": cal.name, "location": str(comp.get("LOCATION", "")) or None,
                })
        return sorted(out, key=lambda x: x["start"] or "")

    def add_event(self, title: str, start: str, end: str | None = None, location: str | None = None,
                  calendar: str = "Famille") -> dict:
        """Create a VEVENT in the family calendar (else the first non-task calendar)."""
        try:
            cals = [c for c in self._client.principal().calendars() if c.name not in CalDavTaskStore.LISTS]
        except Exception as exc:
            raise ConnectorError("Le serveur d'agenda est injoignable.") from exc
        target = next((c for c in cals if c.name == calendar), cals[0] if cals else None)
        if target is None:
            raise ConnectorError("Aucun agenda disponible pour ajouter le rendez-vous.")
        st = parse_iso(start)
        en = parse_iso(end) if end else None
        if isinstance(st, datetime) and en is None:
            en = st + timedelta(hours=1)
        cal = icalendar.Calendar()
        cal.add("prodid", "-//SecondBrain Hub//FR")
        cal.add("version", "2.0")
        ev = icalendar.Event()
        uid = str(uuid.uuid4())
        ev.add("uid", uid)
        ev.add("summary", title)
        ev.add("dtstamp", datetime.now(timezone.utc))
        ev.add("dtstart", st)
        if en is not None:
            ev.add("dtend", en)
        if location:
            ev.add("location", location)
        cal.add_component(ev)
        try:
            target.save_event(ical=cal.to_ical().decode())
        except Exception as exc:
            raise ConnectorError("Impossible d'enregistrer le rendez-vous sur le serveur d'agenda.") from exc
        return {"id": uid, "title": title, "start": _norm_dt(st), "end": _norm_dt(en),
                "calendar": target.name, "location": location}
