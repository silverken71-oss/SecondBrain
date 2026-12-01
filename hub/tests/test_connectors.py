import imaplib
import json
from datetime import date, datetime

import httpx
import icalendar
import pytest

from app.connectors.base import ConnectorError
from app.connectors.caldav_store import CalDavCalendarStore, CalDavTaskStore, build_vtodo
from app.connectors.ics import CompositeCalendar, IcsCalendarStore
from app.connectors.imap_mail import ImapMailBox, needs_reply_heuristic, xoauth2_string
from app.connectors.notifier import NtfyNotifier
from app.connectors.paperless import PaperlessStore
from app.timeutil import TZ


# ------------------------------------------------------------------ CalDAV
class FakeTodo:
    def __init__(self, ical):
        self.icalendar_component = icalendar.Calendar.from_ical(ical).walk("VTODO")[0]
        self.completed = False

    def complete(self):
        self.completed = True


class FakeCal:
    def __init__(self, name):
        self.name, self.saved, self.items, self.events = name, [], [], []

    def todos(self, include_completed=False):
        return self.items

    def save_todo(self, ical):
        self.saved.append(ical)
        self.items.append(FakeTodo(ical))

    def search(self, **kw):
        return self.events


class FakeClient:
    def __init__(self, cals):
        self.cals = cals

    def principal(self):
        return self

    def calendars(self):
        return self.cals


def test_vtodo_has_due_and_alarm():
    ical = build_vtodo("Payer la taxe", "2026-12-10T09:00:00+01:00", reminder=True, uid="u1")
    comp = icalendar.Calendar.from_ical(ical).walk("VTODO")[0]
    assert str(comp["UID"]) == "u1" and comp["DUE"].dt.hour == 9
    assert len(comp.walk("VALARM")) == 1
    d = icalendar.Calendar.from_ical(build_vtodo("x", "2026-12-10", True)).walk("VTODO")[0]
    assert d["DUE"].dt == date(2026, 12, 10) and d.walk("VALARM")
    assert not icalendar.Calendar.from_ical(build_vtodo("x", None, True)).walk("VALARM")


def test_caldav_task_store_roundtrip():
    cals = [FakeCal("Tâches"), FakeCal("Courses"), FakeCal("Rappels")]
    store = CalDavTaskStore(FakeClient(cals))
    assert store.list_lists() == ["Tâches", "Courses", "Rappels"]
    t = store.add_task("Appeler", "2026-12-02T09:00:00+01:00", "Rappels", reminder=True)
    assert "BEGIN:VALARM" in cals[2].saved[0]
    listed = store.list_tasks("Rappels")
    assert listed[0]["title"] == "Appeler" and listed[0]["id"] == t["id"] and listed[0]["done"] is False
    assert store.complete_task(t["id"])["done"] is True and cals[2].items[0].completed
    with pytest.raises(ConnectorError):
        store.complete_task("missing")


def test_caldav_missing_list_and_network_error():
    store = CalDavTaskStore(FakeClient([FakeCal("Tâches")]))
    with pytest.raises(ConnectorError, match="Courses"):
        store.list_tasks("Courses")

    class Down:
        def principal(self):
            raise OSError("no route")
    with pytest.raises(ConnectorError):
        CalDavTaskStore(Down()).list_tasks("Tâches")


def test_caldav_events():
    ev = icalendar.Calendar.from_ical(
        "BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\nUID:e1\nDTSTART:20261201T090000Z\n"
        "DTEND:20261201T100000Z\nSUMMARY:Dentiste\nLOCATION:Reims\nEND:VEVENT\nEND:VCALENDAR\n")

    class E:
        icalendar_component = ev.walk("VEVENT")[0]
    agenda = FakeCal("Famille")
    agenda.events = [E()]
    out = CalDavCalendarStore(FakeClient([agenda, FakeCal("Tâches")])).list_events(date(2026, 12, 1), date(2026, 12, 2))
    assert out[0]["title"] == "Dentiste" and out[0]["calendar"] == "Famille" and out[0]["start"].startswith("2026-12-01T10:00")


# ------------------------------------------------------------------ ICS
ICS = """BEGIN:VCALENDAR
VERSION:2.0
X-WR-CALNAME:Pro
BEGIN:VEVENT
UID:a
DTSTART:20261202T080000Z
DTEND:20261202T090000Z
SUMMARY:Point client
END:VEVENT
BEGIN:VEVENT
UID:b
DTSTART:20261130T080000Z
DTEND:20261130T090000Z
RRULE:FREQ=DAILY;COUNT=5
SUMMARY:Stand-up
END:VEVENT
BEGIN:VEVENT
UID:c
DTSTART;VALUE=DATE:20270101
SUMMARY:Hors plage
END:VEVENT
END:VCALENDAR
"""


def test_ics_events_and_recurrence():
    store = IcsCalendarStore(["https://x.example/a.ics"], fetch=lambda u: ICS)
    ev = store.list_events(date(2026, 12, 1), date(2026, 12, 3))
    titles = [e["title"] for e in ev]
    assert titles.count("Stand-up") == 3 and "Point client" in titles and "Hors plage" not in titles
    assert ev[0]["calendar"] == "Pro"


def test_ics_failure_and_composite():
    def boom(u):
        raise httpx.ConnectError("down")
    bad = IcsCalendarStore(["https://x.example/a.ics"], fetch=boom)
    with pytest.raises(ConnectorError):
        bad.list_events(date(2026, 12, 1), date(2026, 12, 2))
    good = IcsCalendarStore(["https://x.example/a.ics"], fetch=lambda u: ICS)
    comp = CompositeCalendar([bad, good])
    assert comp.list_events(date(2026, 12, 1), date(2026, 12, 3)) and comp.last_errors
    with pytest.raises(ConnectorError):
        CompositeCalendar([bad]).list_events(date(2026, 12, 1), date(2026, 12, 2))


# ------------------------------------------------------------------ Paperless
def paperless(handler):
    return PaperlessStore("http://p.local", "TOK", transport=httpx.MockTransport(handler),
                          today=lambda: date(2026, 12, 1))


def test_paperless_documents():
    seen = []

    def handler(req: httpx.Request):
        seen.append(req)
        p = req.url.path
        if p == "/api/tags/":
            return httpx.Response(200, json={"results": [{"id": 1, "name": "sensible"}, {"id": 2, "name": "factures"}], "next": None})
        if p == "/api/custom_fields/":
            return httpx.Response(200, json={"results": [{"id": 9, "name": "Expiration"}], "next": None})
        return httpx.Response(200, json={"results": [
            {"id": 10, "title": "Passeport", "tags": [1], "created": "2020-01-01T00:00:00Z",
             "custom_fields": [{"field": 9, "value": "2027-01-10"}]},
            {"id": 11, "title": "Facture", "tags": [2], "created": "2026-11-01", "custom_fields": []},
            {"id": 12, "title": "Contrat", "tags": [], "created": "2026-01-01",
             "custom_fields": [{"field": 9, "value": "2028-01-01"}]},
        ]})

    store = paperless(handler)
    exp = store.expiring(60)
    assert [d["title"] for d in exp] == ["Passeport"] and exp[0]["sensitive"] is True and exp[0]["expires"] == "2027-01-10"
    assert all(r.headers["authorization"] == "Token TOK" for r in seen)
    assert store.search("facture")[1]["sensitive"] is False
    assert store.recent(5)[0]["url"] == "http://p.local/documents/10/details"


def test_paperless_error():
    store = paperless(lambda r: httpx.Response(500))
    with pytest.raises(ConnectorError):
        store.recent()


# ------------------------------------------------------------------ ntfy
def test_ntfy_post():
    seen = {}

    def handler(req):
        seen.update(url=str(req.url), body=req.content, title=req.headers["title"], prio=req.headers["priority"])
        return httpx.Response(200)
    NtfyNotifier("http://ntfy", "sb", transport=httpx.MockTransport(handler)).send("Entretien à faire", "Chaudière", "high")
    assert seen["url"] == "http://ntfy/sb" and seen["prio"] == "4" and seen["body"] == "Chaudière".encode()


# ------------------------------------------------------------------ IMAP
RAW = (b"From: Mamie <mamie@example.org>\r\nTo: moi@example.org\r\nSubject: Dimanche midi ?\r\n"
       b"Date: Mon, 30 Nov 2026 09:00:00 +0100\r\nMessage-ID: <abc@example.org>\r\n"
       b"Content-Type: text/plain; charset=utf-8\r\n\r\nVous venez dimanche ? Dites-moi.\r\n")
NEWS = (b"From: Shop <noreply@shop.example>\r\nSubject: Promo ?\r\nList-Unsubscribe: <x>\r\n"
        b"Date: Mon, 30 Nov 2026 09:00:00 +0100\r\n\r\nSolde ?\r\n")


class FakeImap:
    last = None

    def __init__(self, host, port):
        FakeImap.last = self
        self.appended, self.auth, self.logged = [], None, None
        self.msgs = {b"1": (b"1 (UID 1 FLAGS (\\Flagged) BODY[] {10}", RAW), b"2": (b"2 (UID 2 FLAGS () BODY[] {10}", NEWS)}

    def login(self, u, p):
        self.logged = (u, p)

    def authenticate(self, mech, cb):
        self.auth = (mech, cb(b""))

    def select(self, folder, readonly=False):
        return "OK", [b"2"]

    def uid(self, cmd, *args):
        if cmd == "SEARCH":
            return "OK", [b"1 2"]
        return "OK", [self.msgs[args[0].encode()], b")"]

    def append(self, folder, flags, date_time, message):
        self.appended.append((folder, flags, message))
        return "OK", [b"done"]

    def logout(self):
        pass


def mailbox(**kw):
    return ImapMailBox("gmail", "imap.x", "moi@example.org", password="pw", imap_factory=FakeImap, **kw)


def test_imap_list_actionable_heuristic():
    out = mailbox().list_actionable(10)
    assert [m["id"] for m in out] == ["2", "1"]
    by = {m["id"]: m for m in out}
    assert by["1"]["needs_reply"] is True and by["2"]["needs_reply"] is False
    assert by["1"]["subject"] == "Dimanche midi ?" and "dimanche" in by["1"]["snippet"]
    assert FakeImap.last.logged == ("moi@example.org", "pw")


def test_imap_save_draft_is_append_with_draft_flag_and_threading():
    box = mailbox(drafts_folder="Brouillons divers")
    box.save_draft("1", "Oui, nous venons.")
    folder, flags, raw = FakeImap.last.appended[0]
    assert flags == r"(\Draft)" and folder == '"Brouillons divers"'
    from email import message_from_bytes
    m = message_from_bytes(raw)
    assert m["In-Reply-To"] == "<abc@example.org>" and m["Subject"] == "Re: Dimanche midi ?"
    assert "mamie@example.org" in m["To"] and m["From"] == "moi@example.org"


def test_imap_xoauth2():
    box = ImapMailBox("hotmail", "outlook.x", "me@hotmail.example", oauth_token="TKN", imap_factory=FakeImap)
    box.list_actionable(1)
    mech, resp = FakeImap.last.auth
    assert mech == "XOAUTH2" and resp == b"user=me@hotmail.example\x01auth=Bearer TKN\x01\x01"
    assert xoauth2_string("a", "b") == b"user=a\x01auth=Bearer b\x01\x01"


def test_imap_connection_error():
    def factory(h, p):
        raise OSError("refused")
    with pytest.raises(ConnectorError):
        ImapMailBox("x", "h", "u", password="p", imap_factory=factory).list_actionable()

    class BadLogin(FakeImap):
        def login(self, u, p):
            raise imaplib.IMAP4.error("AUTH")
    with pytest.raises(ConnectorError):
        ImapMailBox("x", "h", "u", password="p", imap_factory=BadLogin).list_actionable()


def test_needs_reply_flag_and_noreply():
    from email import message_from_bytes, policy
    msg = message_from_bytes(b"From: a@b.c\r\nSubject: info\r\n\r\nrien", policy=policy.default)
    assert needs_reply_heuristic(msg, "rien", False) is False
    assert needs_reply_heuristic(msg, "rien", True) is True
    msg = message_from_bytes(b"From: no-reply@b.c\r\nSubject: ok?\r\n\r\n", policy=policy.default)
    assert needs_reply_heuristic(msg, "?", True) is False


def test_config_parsing():
    from app.config import load_settings
    s = load_settings({"SB_USERS": "a:admin:t1,b:enfant:t2,bad:xx:t3", "SB_ICS_URLS": "u1, u2",
                       "SB_MAIL_ACCOUNTS": json.dumps([{"name": "n", "host": "h", "user": "u"}])})
    assert s.users == {"t1": ("a", "admin"), "t2": ("b", "enfant")}
    assert s.ics_urls == ["u1", "u2"] and s.mail_accounts[0]["name"] == "n"
    assert s.claude_model == "claude-sonnet-5-5" and s.scheduler is True
