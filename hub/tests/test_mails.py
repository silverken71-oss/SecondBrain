"""Mails, décisions, factures, planning pro, mesure (docs/12). No network: fake IMAP/SMTP/LLM."""
import json
import smtplib
from datetime import date
from email.message import EmailMessage

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.router import AIRouter
from app.config import Settings, parse_users
from app.connectors.base import ConnectorError
from app.connectors.caldav_store import CalDavCalendarStore
from app.connectors.imap_mail import ImapMailBox, detect_kind, imap_utf7
from app.connectors.mailparse import parse_incoming, strip_quoted
from app.connectors.paperless import PaperlessStore
from app import bills, mailflow
from app.main import create_app
from conftest import NOW, auth

USERS = "papa:admin:tok-admin,Paul:adulte:tok-paul,Claire:adulte:tok-claire,lea:enfant:tok-enfant,mur:ecran:tok-ecran"


@pytest.fixture
def app():
    return create_app(Settings(demo=True, scheduler=False, users=parse_users(USERS)), clock=lambda: NOW)


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.fixture
def ctx(app):
    return app.state.ctx


def raw_mail(subject="Bonjour", frm="Jean Martin <jean@example.org>", body="Texte.", headers=None, atts=()):
    m = EmailMessage()
    m["From"], m["Subject"], m["Date"] = frm, subject, "Mon, 30 Nov 2026 09:00:00 +0100"
    m["Message-ID"] = "<m1@example.org>"
    for k, v in (headers or {}).items():
        m[k] = v
    m.set_content(body)
    for name, ctype, data in atts:
        main, sub = ctype.split("/")
        m.add_attachment(data, maintype=main, subtype=sub, filename=name)
    return m.as_bytes()


def incoming(*a, uid=1, **k):
    return parse_incoming(raw_mail(*a, **k), uid)


class LLM:
    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def complete(self, prompt, system=""):
        self.calls.append((prompt, system))
        return self.answer


ICS = (b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:x\r\nSUMMARY:Dentiste\r\n"
       b"DTSTART;TZID=Europe/Paris:20261210T143000\r\nDTEND;TZID=Europe/Paris:20261210T150000\r\n"
       b"LOCATION:Cabinet\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")


# ------------------------------------------------------------------ rules
def test_rule_pub_extracts_unsubscribe_url():
    m = incoming("Soldes", "Shop <promo@shop.example>", "-30 %",
                 {"List-Unsubscribe": "<mailto:u@shop.example>, <https://shop.example/unsub?id=1>"})
    r = mailflow.classify_rules(m)
    assert r["category"] == "pub" and r["proposal"] == {"unsubscribe": "https://shop.example/unsub?id=1"}
    r = mailflow.classify_rules(incoming("x", "a@b.example", "y", {"Precedence": "bulk"}))
    assert r["category"] == "pub" and r["proposal"]["unsubscribe"] is None


def test_rule_noreply_info_unless_question():
    assert mailflow.classify_rules(incoming("Votre commande", "Shop <noreply@shop.example>", "Expédiée."))["category"] == "info"
    assert mailflow.classify_rules(incoming("Votre avis ?", "Shop <noreply@shop.example>", "Pouvez-vous noter ?")) is None
    assert mailflow.classify_rules(incoming("Salut", "Jean <jean@example.org>", "Tu viens ?")) is None


def test_rule_ics_is_rdv():
    r = mailflow.classify_rules(incoming("Invitation", "a@b.example", "RDV", atts=[("inv.ics", "text/calendar", ICS)]))
    assert r["category"] == "rdv"
    assert r["proposal"] == {"title": "Dentiste", "start": "2026-12-10T14:30:00+01:00",
                             "end": "2026-12-10T15:00:00+01:00", "location": "Cabinet"}


def test_rule_facture_pdf_amount_and_due():
    body = "Montant TTC à payer : 1 084,20 €. Date d'échéance : 04/12/2026. Prélèvement automatique."
    m = incoming("Votre avis d'échéance", "EDF <noreply@edf.example>", body,
                 atts=[("facture.pdf", "application/pdf", b"%PDF-1.4")])
    r = mailflow.classify_rules(m)
    assert r["category"] == "facture"
    assert r["proposal"]["amount"] == 1084.20 and r["proposal"]["due"] == "2026-12-04"
    assert r["proposal"]["attachment"] == "facture.pdf" and len(r["summary"]) <= 200


def test_rule_papier_and_no_pdf_no_rule():
    pdf = [("a.pdf", "application/pdf", b"%PDF")]
    r = mailflow.classify_rules(incoming("Votre attestation", "Caf <caf@example.org>", "Ci-joint.", atts=pdf))
    assert r["category"] == "papier" and r["proposal"]["tags"] == ["à vérifier"]
    assert mailflow.classify_rules(incoming("Votre attestation", "Caf <caf@example.org>", "Ci-joint.")) is None


def test_quoted_replies_and_signature_stripped():
    text = "Oui merci.\n> ancien message\nLe 12 nov. 2026 à 10:00, Jean <j@x.fr> a écrit :\n> blabla\n"
    assert strip_quoted(text) == "Oui merci."
    assert strip_quoted("Bonjour\n-- \nJean\n06 00 00") == "Bonjour"
    assert len(strip_quoted("a" * 20000)) == 8000


# ------------------------------------------------------------------ AI
def test_validate_ai_ok_and_invalid():
    fam = [{"name": "Paul"}]
    ok = mailflow.validate_ai('Voici :\n```json\n{"category":"tache","summary":"S","proposal":'
                              '{"title":"Appeler","due":"2026-12-05","who":"paul"}}\n```', fam, "Paul")
    assert ok["proposal"] == {"title": "Appeler", "due": "2026-12-05", "who": "Paul"}
    r = mailflow.validate_ai('{"category":"repondre","summary":"S","proposal":{"draft":"Bonjour,\\n\\nOui."}}', fam, "Paul")
    assert r["proposal"]["draft"].endswith("Cordialement,\nPaul")
    for bad in ("pas du json", '{"category":"banane","summary":"x","proposal":{}}',
                '{"category":"repondre","summary":"x","proposal":{}}',
                '{"category":"rdv","summary":"x","proposal":{"title":"t","start":"demain"}}', None, ""):
        assert mailflow.validate_ai(bad, fam, "Paul") is None


def test_ai_failure_falls_back(ctx):
    ctx.router = AIRouter(claude=LLM("n'importe quoi"))
    r = mailflow.classify(ctx, incoming("Info", "Jean <jean@example.org>", "Le local est fermé lundi."), "Paul")
    assert r["category"] == "info" and r["summary"].startswith("Le local")
    r = mailflow.classify(ctx, incoming("Question", "Jean <jean@example.org>", "Vous venez ?"), "Paul")
    assert r["category"] == "repondre" and "[à compléter]" in r["proposal"]["draft"]
    assert r["provider"] == "none"


def test_ai_used_for_ordinary_mail(ctx):
    llm = LLM('{"category":"repondre","summary":"Jean demande si vous venez.","proposal":{"draft":"Bonjour Jean,\\n\\nOui.\\n\\nPaul"}}')
    ctx.router = AIRouter(claude=llm)
    r = mailflow.classify(ctx, incoming("Dimanche", "Jean <jean@example.org>", "Vous venez dimanche ?"), "Paul")
    assert r["category"] == "repondre" and r["provider"] == "claude" and not r["sensitive"]
    assert "Paul" in llm.calls[0][1] and "2026-12-01" in llm.calls[0][0]


def test_sensitive_never_goes_to_claude(ctx):
    claude, ollama = LLM('{"category":"info","summary":"x","proposal":{}}'), LLM('{"category":"info","summary":"local","proposal":{}}')
    m = incoming("Mes coordonnées", "Jean <jean@example.org>", "Mon IBAN FR76 3000 6000 0112 3456 7890 189, ok ?")
    ctx.router = AIRouter(claude=claude)
    r = mailflow.classify(ctx, m, "Paul")
    assert r["sensitive"] and r["provider"] == "none" and not claude.calls and r["category"] == "repondre"
    ctx.router = AIRouter(claude=claude, ollama=ollama)
    r = mailflow.classify(ctx, m, "Paul")
    assert r["sensitive"] and r["provider"] == "ollama" and ollama.calls and not claude.calls


# ------------------------------------------------------------------ IMAP: UID tracking, labels, forbidden commands
class RecImap:
    msgs: dict = {}
    uidvalidity = b"5"
    perm = b"(\\Answered \\Flagged \\*)"
    log: list = []

    def __init__(self, host, port):
        self.selected_ro = None

    def login(self, u, p):
        RecImap.log.append(("login",))

    def authenticate(self, mech, cb):
        RecImap.log.append(("authenticate", mech))

    def select(self, folder, readonly=False):
        RecImap.log.append(("select", folder, readonly))
        return "OK", [b"3"]

    def response(self, name):
        RecImap.log.append(("response", name))
        return name, [{"UIDVALIDITY": self.uidvalidity, "PERMANENTFLAGS": self.perm}.get(name)]

    def uid(self, cmd, *args):
        RecImap.log.append(("uid", cmd) + args)
        if cmd == "SEARCH":
            if args[1] == "UID":
                lo = int(args[2].split(":")[0])
                return "OK", [b" ".join(str(u).encode() for u in sorted(RecImap.msgs) if u >= lo or True)]
            return "OK", [b" ".join(str(u).encode() for u in sorted(RecImap.msgs))]
        if cmd == "FETCH":
            return "OK", [(b"%s (BODY[] {1}" % args[0].encode(), RecImap.msgs[int(args[0])]), b")"]
        if cmd == "STORE":
            return "OK", [b"done"]
        raise AssertionError(f"commande IMAP interdite : {cmd}")

    def append(self, folder, flags, date_time, message):
        RecImap.log.append(("append", folder, flags))
        RecImap.sent = message
        return "OK", [b"ok"]

    def logout(self):
        RecImap.log.append(("logout",))

    def __getattr__(self, name):  # expunge, store, copy, delete, move...
        RecImap.log.append(("FORBIDDEN", name))
        raise AssertionError(f"commande IMAP interdite : {name}")


@pytest.fixture
def imap():
    RecImap.log = []
    RecImap.uidvalidity, RecImap.perm = b"5", b"(\\Answered \\Flagged \\*)"
    RecImap.msgs = {1: raw_mail("Dimanche ?", body="Vous venez ?"),
                    2: raw_mail("Soldes", "Shop <p@shop.example>", "x", {"List-Unsubscribe": "<https://s.example/u>"}),
                    3: raw_mail("Votre commande", "Shop <noreply@shop.example>", "Expédiée.")}
    return RecImap


def box(kind="imap", **kw):
    return ImapMailBox("acc", "imap.x", "paul@example.org", password="pw", imap_factory=RecImap, owner="Paul",
                       kind=kind, **kw)


def plug(ctx, b):
    ctx.mailboxes = {"acc": b}
    ctx.router = AIRouter()
    ctx.settings.demo = False  # the canned demo AI is not used


def commands(imap):
    return [e for e in imap.log if e[0] in ("uid", "append", "FORBIDDEN")]


def test_uid_tracking_no_reprocessing(ctx, imap):
    plug(ctx, box())
    assert mailflow.refresh_all(ctx)["new"] == 3
    st = ctx.db.query("SELECT * FROM mail_state WHERE account='acc'")[0]
    assert (st["uidvalidity"], st["last_uid"]) == (5, 3)
    imap.log.clear()
    assert mailflow.refresh_all(ctx)["new"] == 0
    assert ("uid", "SEARCH", None, "UID", "4:*") in imap.log
    assert not [e for e in imap.log if e[:2] == ("uid", "FETCH")]  # nothing re-fetched
    imap.msgs[4] = raw_mail("Autre", body="Rien.")
    imap.log.clear()
    assert mailflow.refresh_all(ctx)["new"] == 1
    assert [e[2] for e in imap.log if e[:2] == ("uid", "FETCH")] == ["4"]
    assert len(ctx.db.query("SELECT 1 FROM decisions WHERE account='acc'")) == 4


def test_fetch_uses_peek_and_readonly(ctx, imap):
    plug(ctx, box())
    mailflow.refresh_all(ctx)
    fetches = [e for e in imap.log if e[:2] == ("uid", "FETCH")]
    assert fetches and all(e[3] == "(BODY.PEEK[])" for e in fetches)
    assert ("select", "INBOX", True) in imap.log


def test_gmail_labels_no_forbidden_commands(ctx, imap):
    plug(ctx, box("gmail"))
    mailflow.refresh_all(ctx)
    stores = [e for e in imap.log if e[:2] == ("uid", "STORE")]
    assert len(stores) == 3 and all(e[3] == "+X-GM-LABELS" for e in stores)
    assert any("SecondBrain/Pub" in e[4] for e in stores) and any("&AMA-" in e[4] for e in stores)  # À encoded
    assert_no_forbidden(imap)


def test_keyword_labels_only_with_permanent_star(ctx, imap):
    plug(ctx, box())
    mailflow.refresh_all(ctx)
    stores = [e for e in imap.log if e[:2] == ("uid", "STORE")]
    assert {e[4] for e in stores} == {"(SecondBrain_repondre)", "(SecondBrain_pub)", "(SecondBrain_info)"}
    assert all(e[3] == "+FLAGS" for e in stores)
    assert_no_forbidden(imap)
    imap.log.clear()
    imap.perm = b"(\\Answered \\Flagged)"
    imap.msgs[4] = raw_mail("Salut", body="Rien.")
    mailflow.refresh_all(ctx)
    assert not [e for e in imap.log if e[:2] == ("uid", "STORE")]  # skipped silently


def assert_no_forbidden(imap):
    for e in imap.log:
        assert e[0] != "FORBIDDEN", e
        if e[:2] == ("uid", "STORE"):
            assert "Deleted" not in " ".join(map(str, e)) and e[3] in ("+X-GM-LABELS", "+FLAGS")
        if e[0] == "uid":
            assert e[1] in ("SEARCH", "FETCH", "STORE"), e  # never COPY / MOVE / EXPUNGE
        if e[0] == "append":
            raise AssertionError("aucun APPEND pendant l'ingestion")


def test_uidvalidity_change_resets_window(ctx, imap):
    plug(ctx, box())
    mailflow.refresh_all(ctx)
    imap.uidvalidity = b"9"
    imap.log.clear()
    mailflow.refresh_all(ctx)
    assert ("uid", "SEARCH", None, "ALL") in imap.log
    assert ctx.db.query("SELECT uidvalidity FROM mail_state WHERE account='acc'")[0]["uidvalidity"] == 9


def test_imap_utf7_and_kind():
    assert imap_utf7("SecondBrain/À répondre") == "SecondBrain/&AMA- r&AOk-pondre"
    assert imap_utf7("A&B") == "A&-B"
    assert detect_kind({"host": "imap.gmail.com"}) == "gmail" and detect_kind({"host": "outlook.office365.com"}) == "outlook"
    assert detect_kind({"host": "imap.x", "kind": "gmail"}) == "gmail" and detect_kind({"host": "imap.univ.fr"}) == "imap"
    b = ImapMailBox.from_config({"name": "h", "host": "outlook.office365.com", "user": "u@h.fr", "owner": "Paul",
                                 "smtp_port": 465})
    assert (b.owner, b.kind, b._smtp_host, b._smtp_port) == ("Paul", "outlook", "smtp.office365.com", 465)


# ------------------------------------------------------------------ SMTP
class FakeSmtp:
    last = None

    def __init__(self, host, port):
        FakeSmtp.last = self
        self.host, self.port, self.calls, self.sent = host, port, [], None

    def ehlo(self):
        self.calls.append("ehlo")

    def starttls(self, context=None):
        self.calls.append("starttls")

    def login(self, u, p):
        self.calls.append(("login", u))

    def auth(self, mech, obj, initial_response_ok=True):
        self.calls.append(("auth", mech, obj()))

    def send_message(self, msg):
        self.sent = msg

    def quit(self):
        self.calls.append("quit")


def decision(ctx, account="gmail", category="repondre"):
    return ctx.db.query("SELECT * FROM decisions WHERE account=? AND category=? ORDER BY id", (account, category))[0]


def test_send_real_smtp_starttls_and_sent_copy(ctx, client, imap):
    d = decision(ctx, "hotmail", "repondre")
    b = ImapMailBox("hotmail", "outlook.office365.com", "claire@hotmail.example", oauth_token="TOK",
                    imap_factory=RecImap, owner="Claire", kind="outlook", smtp_factory=FakeSmtp)
    ctx.mailboxes["hotmail"], ctx.settings.demo = b, False
    r = client.post(f"/api/decisions/{d['id']}/send", headers=auth("claire"), json={"body": "Bonjour,\nOui.", "confirm": True})
    assert r.status_code == 200 and r.json()["sent"] is True and r.json()["demo"] is False and r.json()["sent_copy"]
    s = FakeSmtp.last
    assert (s.host, s.port) == ("smtp.office365.com", 587) and "starttls" in s.calls
    assert ("auth", "XOAUTH2", "user=claire@hotmail.example\x01auth=Bearer TOK\x01\x01") in s.calls
    assert s.sent["In-Reply-To"] == d["message_id"] and s.sent["Subject"].startswith("Re: ")
    assert imap.log[-2][0] == "append" and imap.log[-2][1] == "Sent"


def test_send_gmail_no_sent_copy_and_ssl_port(ctx, client, imap):
    d = decision(ctx, "gmail", "repondre")
    b = ImapMailBox("gmail", "imap.gmail.com", "paul@gmail.example", password="pw", imap_factory=RecImap,
                    owner="Paul", kind="gmail", smtp_port=465, smtp_factory=FakeSmtp)
    ctx.mailboxes["gmail"], ctx.settings.demo = b, False
    r = client.post(f"/api/decisions/{d['id']}/send", headers=auth("paul"), json={"body": "Oui.", "confirm": True})
    assert r.status_code == 200 and r.json()["sent_copy"] is False
    assert FakeSmtp.last.port == 465 and "starttls" not in FakeSmtp.last.calls
    assert not [e for e in imap.log if e[0] == "append"]


def test_send_smtp_failure_is_502_and_not_marked(ctx, client):
    class Down(FakeSmtp):
        def send_message(self, msg):
            raise smtplib.SMTPException("boom")
    d = decision(ctx, "gmail", "repondre")
    ctx.mailboxes["gmail"] = ImapMailBox("gmail", "imap.gmail.com", "p@g.example", password="x", owner="Paul",
                                         kind="gmail", smtp_factory=Down)
    ctx.settings.demo = False
    r = client.post(f"/api/decisions/{d['id']}/send", headers=auth("paul"), json={"body": "Oui", "confirm": True})
    assert r.status_code == 502
    assert decision(ctx)["status"] == "pending" and not ctx.db.query("SELECT 1 FROM mail_audit")


# ------------------------------------------------------------------ API: decisions
def test_demo_decisions_cover_all_categories(client):
    rows = client.get("/api/decisions?status=pending", headers=auth("admin")).json()
    assert len(rows) == 10 and {r["category"] for r in rows} == set(mailflow.CATEGORIES)
    fac = next(r for r in rows if r["category"] == "facture")
    assert fac["proposal"]["amount"] == 54.9 and fac["proposal"]["due"] == "2026-12-06"
    assert next(r for r in rows if r["category"] == "rdv")["proposal"]["start"].startswith("2026-12-06T18:00")
    assert next(r for r in rows if r["category"] == "pub")["proposal"]["unsubscribe"].startswith("https://")
    assert set(rows[0]) == {"id", "account", "owner", "from", "subject", "date", "category", "summary",
                            "proposal", "sensitive", "provider", "status"}
    assert all(len(r["summary"]) <= 200 for r in rows)
    assert "body" not in json.dumps(rows) and "Bonjour, pouvez-vous confirmer" not in json.dumps(rows)


def test_decisions_visibility_by_owner(client):
    paul = client.get("/api/decisions", headers=auth("paul")).json()
    claire = client.get("/api/decisions", headers=auth("claire")).json()
    assert {r["owner"] for r in paul} == {"Paul"} and {r["owner"] for r in claire} == {"Claire"}
    assert len(paul) + len(claire) == 10
    for h in (auth("enfant"), auth("ecran")):
        assert client.get("/api/decisions", headers=h).status_code == 403
    assert client.get("/api/decisions?status=zzz", headers=auth("admin")).status_code == 422


def by_cat(client, cat, who="admin"):
    return next(r for r in client.get("/api/decisions", headers=auth(who)).json() if r["category"] == cat)


def test_accept_tache(client, ctx):
    d = by_cat(client, "tache")
    r = client.post(f"/api/decisions/{d['id']}/accept", headers=auth("paul"), json={"edits": {"title": "Valider le devis"}})
    assert r.status_code == 200 and r.json()["status"] == "done"
    t = r.json()["result"]["task"]
    assert t["title"] == "Valider le devis" and t["who"] == "Paul" and t["due"] == "2026-12-04"
    assert any(x["id"] == t["id"] for x in ctx.tasks.list_tasks("Tâches"))
    assert client.post(f"/api/decisions/{d['id']}/accept", headers=auth("paul")).status_code == 409


def test_accept_facture_rdv_repondre_papier(client, ctx):
    f = client.post(f"/api/decisions/{by_cat(client, 'facture')['id']}/accept", headers=auth("admin"), json={}).json()
    assert f["result"]["bill"]["amount"] == 54.9 and f["result"]["bill"]["source"] == "mail"
    assert any(b["label"].startswith("Veolia") for b in client.get("/api/bills", headers=auth("enfant")).json())
    r = client.post(f"/api/decisions/{by_cat(client, 'rdv')['id']}/accept", headers=auth("admin"), json={}).json()
    ev = r["result"]["event"]
    assert ev["title"] == "Réunion parents-professeurs" and ev["location"] == "Collège Jean Moulin"
    assert any(e["title"] == ev["title"] for e in client.get("/api/calendar?days=10", headers=auth("enfant")).json())
    rep = by_cat(client, "repondre", "paul")
    r = client.post(f"/api/decisions/{rep['id']}/accept", headers=auth("paul"), json={"edits": {"draft": "Bonjour, modifié.\nPaul"}})
    assert r.json()["result"] == {"draft_saved": True} and r.json()["proposal"]["draft"].startswith("Bonjour, modifié")
    assert ctx.mailboxes[rep["account"]].drafts[-1]["body"].startswith("Bonjour, modifié")
    pap = by_cat(client, "papier")
    assert pap["proposal"] == {"attachment": "attestation-scolarite.pdf", "tags": ["à vérifier"]}
    assert client.post(f"/api/decisions/{pap['id']}/accept", headers=auth("admin")).json()["status"] == "done"
    docs = client.get("/api/documents?q=attestation", headers=auth("admin")).json()
    assert docs and "à vérifier" in docs[0]["tags"]  # uploaded at ingestion, not at accept


def test_accept_pub_info_and_ignore(client):
    pub, info = by_cat(client, "pub"), by_cat(client, "info")
    assert client.post(f"/api/decisions/{pub['id']}/accept", headers=auth("admin")).json()["result"] == {}
    r = client.post(f"/api/decisions/{info['id']}/ignore", headers=auth("admin"))
    assert r.json()["status"] == "ignored"
    assert client.post(f"/api/decisions/{info['id']}/ignore", headers=auth("admin")).status_code == 409
    assert client.post("/api/decisions/9999/ignore", headers=auth("admin")).status_code == 404


def test_accept_invalid_edits_and_owner_check(client):
    d = by_cat(client, "tache", "paul")
    assert client.post(f"/api/decisions/{d['id']}/accept", headers=auth("paul"), json={"edits": {"title": ""}}).status_code == 422
    assert client.post(f"/api/decisions/{d['id']}/accept", headers=auth("claire"), json={}).status_code == 403
    assert client.post(f"/api/decisions/{d['id']}/ignore", headers=auth("enfant")).status_code == 403


def test_send_permissions_and_demo_has_no_network(client, ctx, monkeypatch):
    def no_net(*a, **k):
        raise AssertionError("réseau interdit en démo")
    monkeypatch.setattr(smtplib, "SMTP", no_net)
    monkeypatch.setattr(smtplib, "SMTP_SSL", no_net)
    d = by_cat(client, "repondre", "paul")
    url = f"/api/decisions/{d['id']}/send"
    ok = {"body": "Bonjour,\nOui.\nPaul", "confirm": True}
    assert client.post(url, headers=auth("claire"), json=ok).status_code == 403
    assert client.post(url, headers=auth("enfant"), json=ok).status_code == 403
    assert client.post(url, headers=auth("paul"), json={"body": "Oui"}).status_code == 400
    assert client.post(url, headers=auth("paul"), json={"body": "Oui", "confirm": False}).status_code == 400
    assert not ctx.db.query("SELECT 1 FROM mail_audit")
    r = client.post(url, headers=auth("paul"), json=ok)
    assert r.status_code == 200 and r.json()["sent"] is True and r.json()["demo"] is True
    audit = ctx.db.query("SELECT * FROM mail_audit")
    assert len(audit) == 1 and audit[0]["decision_id"] == d["id"] and audit[0]["user"] == "Paul" and audit[0]["demo"] == 1
    assert "Oui" not in json.dumps(audit)  # no body in the audit
    assert client.post(url, headers=auth("paul"), json=ok).status_code == 409
    other = by_cat(client, "repondre", "claire")  # admin may send for anyone
    assert client.post(f"/api/decisions/{other['id']}/send", headers=auth("admin"), json=ok).status_code == 200


def test_regenerate_new_draft_with_instructions(client, ctx):
    d = by_cat(client, "repondre", "paul")
    llm = LLM("Bonjour Mamie,\n\nNous serons quatre.")
    ctx.router = AIRouter(claude=llm)
    r = client.post(f"/api/decisions/{d['id']}/regenerate", headers=auth("paul"), json={"instructions": "Dis que nous serons quatre"})
    assert r.status_code == 200 and r.json()["provider"] == "claude"
    assert r.json()["proposal"]["draft"].endswith("Cordialement,\nPaul") and "quatre" in r.json()["proposal"]["draft"]
    assert "Dis que nous serons quatre" in llm.calls[0][0] and "Bonjour Mamie" in llm.calls[0][0]
    assert client.post(f"/api/decisions/{d['id']}/regenerate", headers=auth("claire"), json={}).status_code == 403
    assert client.post(f"/api/decisions/{by_cat(client, 'pub')['id']}/regenerate", headers=auth("admin"), json={}).status_code == 400


def test_regenerate_sensitive_instructions_not_to_claude(client, ctx):
    d = by_cat(client, "repondre", "paul")
    llm = LLM("x")
    ctx.router = AIRouter(claude=llm)
    r = client.post(f"/api/decisions/{d['id']}/regenerate", headers=auth("paul"), json={"instructions": "Joins mon IBAN"})
    assert not llm.calls and r.json()["sensitive"] is True and "[à compléter]" in r.json()["proposal"]["draft"]


def test_refresh_endpoint(client):
    assert client.post("/api/decisions/refresh", headers=auth("paul")).json()["new"] == 0  # demo already ingested
    assert client.post("/api/decisions/refresh", headers=auth("enfant")).status_code == 403


# ------------------------------------------------------------------ bills
def test_bills_recurrence_monthly_yearly(client, ctx):
    h = auth("paul")
    b = client.post("/api/bills", headers=h, json={"label": "Loyer", "amount": 700, "due": "2026-01-31", "recurrence": "monthly"}).json()
    assert b["source"] == "manuel" and b["paid"] is False and b["id"]
    r = client.post(f"/api/bills/{b['id']}/paid", headers=h).json()
    assert r["paid"] is True and r["next"]["due"] == "2026-02-28" and r["next"]["amount"] == 700
    assert client.post(f"/api/bills/{b['id']}/paid", headers=h).json()["next"] is None  # idempotent
    y = client.post("/api/bills", headers=h, json={"label": "Assur", "due": "2026-03-15", "recurrence": "yearly"}).json()
    assert client.post(f"/api/bills/{y['id']}/paid", headers=h).json()["next"]["due"] == "2027-03-15"
    one = client.post("/api/bills", headers=h, json={"label": "Taxe", "due": "2026-12-20"}).json()
    assert client.post(f"/api/bills/{one['id']}/paid", headers=h).json()["next"] is None
    assert client.delete(f"/api/bills/{one['id']}", headers=h).json() == {"deleted": True}
    assert client.delete(f"/api/bills/{one['id']}", headers=h).status_code == 404


def test_bills_list_roles_and_validation(client):
    rows = client.get("/api/bills?days=60", headers=auth("enfant")).json()
    assert len(rows) == 3 and rows[0]["days_left"] == 3 and rows[0]["amount"] == 84.2 and rows == sorted(rows, key=lambda b: b["due"])
    assert [b["label"] for b in client.get("/api/bills?days=10", headers=auth("enfant")).json()] == ["Électricité"]
    assert client.get("/api/bills", headers=auth("ecran")).status_code == 200
    for h in (auth("enfant"), auth("ecran")):
        assert client.post("/api/bills", headers=h, json={"label": "x"}).status_code == 403
        assert client.post("/api/bills/1/paid", headers=h).status_code == 403
        assert client.delete("/api/bills/1", headers=h).status_code == 403
    p = auth("paul")
    assert client.post("/api/bills", headers=p, json={"label": "x", "recurrence": "weekly"}).status_code == 422
    assert client.post("/api/bills", headers=p, json={"label": "x", "recurrence": "monthly"}).status_code == 422
    assert client.post("/api/bills", headers=p, json={"label": "x", "due": "demain"}).status_code == 422
    assert client.post("/api/bills", headers=p, json={"label": "x", "amount": -3}).status_code == 422
    assert client.post("/api/bills/999/paid", headers=p).status_code == 404


def test_bills_month_end_helper():
    assert bills.add_months(date(2026, 12, 31), 2) == date(2027, 2, 28)
    assert bills.next_due(date(2024, 2, 29), "yearly") == date(2025, 2, 28)


# ------------------------------------------------------------------ pro planning + conflicts
def conflicts(client, days=14, who="enfant"):
    return client.get(f"/api/conflicts?days={days}", headers=auth(who)).json()


def test_demo_pattern_and_conflicts(client):
    pat = client.get("/api/pro/pattern", headers=auth("paul")).json()
    assert [(s["weekday"], s["end"]) for s in pat["Paul"]] == [(0, "19:00"), (1, "19:00"), (2, "12:00"), (3, "19:00"), (4, "19:00")]
    cs = conflicts(client, 7)
    assert cs and {c["member"] for c in cs} == {"Paul"} and {c["kind"] for c in cs} == {"depose", "recupere"}
    mon = next(c for c in cs if c["date"] == "2026-12-07" and c["kind"] == "depose")
    assert mon["detail"] == "Dépose Léa 08:30 · consultations 08:00-19:00"
    # Wednesday afternoon is free but the drop at 08:30 is still inside the morning slot
    assert any(c["date"] == "2026-12-02" and c["kind"] == "depose" for c in cs)
    assert not any(c["date"] == "2026-12-02" and c["kind"] == "recupere" for c in cs)  # Claire picks up that day
    assert client.get("/api/conflicts", headers=auth("ecran")).status_code == 200


def test_conflict_disappears_with_off_exception(client):
    h = auth("paul")
    assert any(c["date"] == "2026-12-02" and c["member"] == "Paul" for c in conflicts(client))
    r = client.post("/api/pro/exception", headers=h, json={"member": "Paul", "date": "2026-12-02", "off": True, "label": "Congé"})
    assert r.status_code == 200 and r.json() == {"member": "Paul", "date": "2026-12-02", "start": None, "end": None,
                                                 "label": "Congé", "off": True}
    assert not any(c["date"] == "2026-12-02" for c in conflicts(client))
    assert any(c["date"] == "2026-12-01" for c in conflicts(client))  # other days untouched
    assert client.delete("/api/pro/exception?member=Paul&date=2026-12-02", headers=h).json() == {"deleted": True}
    assert any(c["date"] == "2026-12-02" for c in conflicts(client))
    assert client.delete("/api/pro/exception?member=Paul&date=2026-12-02", headers=h).status_code == 404


def test_exception_with_other_hours_and_defaults(client):
    h = auth("paul")
    client.post("/api/pro/exception", headers=h, json={"member": "Paul", "date": "2026-12-07", "start": "10:00", "end": "20:00", "label": "Garde"})
    cs = conflicts(client)
    assert not any(c["date"] == "2026-12-07" and c["kind"] == "depose" for c in cs)  # 08:30 < 10:00
    # a child with no times uses 08:00 / 18:00 (SB_CHILDCARE_DEFAULT_TIMES)
    client.put("/api/childcare/pattern", headers=h, json={"child": "Léa", "days": [
        {"weekday": 3, "drop_by": "Paul", "pick_by": "Paul"}]})
    thu = [c for c in conflicts(client) if c["date"] == "2026-12-03"]
    assert {(c["kind"], c["detail"][:12]) for c in thu} == {("depose", "Dépose Léa 0"), ("recupere", "Récupération")}
    assert "18:00" in next(c for c in thu if c["kind"] == "recupere")["detail"]


def test_pro_pattern_put_and_validation(client):
    h = auth("paul")
    r = client.put("/api/pro/pattern", headers=h, json={"Claire": [{"weekday": 1, "start": "09:00", "end": "17:00", "label": "Cabinet"}]})
    assert r.json()["Claire"][0]["label"] == "Cabinet" and "Paul" in r.json()
    assert client.put("/api/pro/pattern", headers=h, json={"Claire": []}).json().get("Claire") is None
    for bad in ({"Zorro": []}, {"Paul": [{"weekday": 9, "start": "08:00", "end": "09:00"}]},
                {"Paul": [{"weekday": 1, "start": "10:00", "end": "09:00"}]}, {"Paul": [{"weekday": 1, "start": "8h", "end": "9:00"}]}):
        assert client.put("/api/pro/pattern", headers=h, json=bad).status_code == 422
    assert client.post("/api/pro/exception", headers=h, json={"member": "Paul", "date": "2026-12-08", "start": "08:00"}).status_code == 422
    for hh in (auth("enfant"), auth("ecran")):
        assert client.get("/api/pro/pattern", headers=hh).status_code == 403
        assert client.post("/api/pro/exception", headers=hh, json={"member": "Paul", "date": "2026-12-08", "off": True}).status_code == 403


def test_pro_exceptions_listing(client):
    h = auth("paul")
    for d, off in (("2026-12-20", True), ("2026-12-08", False), ("2026-11-20", True), ("2027-03-01", True)):
        body = {"member": "Paul", "date": d, "off": off}
        if not off:
            body.update(start="08:00", end="20:00", label="Garde")
        client.post("/api/pro/exception", headers=h, json=body)
    client.post("/api/pro/exception", headers=h, json={"member": "Claire", "date": "2026-12-09", "off": True})
    rows = client.get("/api/pro/exceptions", headers=h).json()
    assert [r["date"] for r in rows] == ["2026-12-08", "2026-12-09", "2026-12-20"]  # past and > 60 days excluded
    assert rows[0] == {"member": "Paul", "date": "2026-12-08", "start": "08:00", "end": "20:00", "label": "Garde", "off": False}
    assert [r["date"] for r in client.get("/api/pro/exceptions?member=Paul", headers=h).json()] == ["2026-12-08", "2026-12-20"]
    assert [r["date"] for r in client.get("/api/pro/exceptions?days=120", headers=h).json()][-1] == "2027-03-01"
    assert client.get("/api/pro/exceptions", headers=auth("enfant")).status_code == 403


# ------------------------------------------------------------------ stats + dashboard
def test_stats_demo_seven_days(client):
    s = client.get("/api/stats/mail?days=7", headers=auth("paul")).json()
    for k in ("received", "auto_sorted", "decisions", "done", "sent", "ignored", "by_category", "est_minutes_saved"):
        assert k in s
    assert s["received"] > 10 and s["auto_sorted"] > 0 and s["by_category"]["pub"] >= 1
    assert s["est_minutes_saved"] == round(s["auto_sorted"] * 0.5 + s["sent"] * 3)
    assert client.get("/api/stats/mail?days=1", headers=auth("paul")).json()["received"] == 10  # today's ingestion
    assert client.get("/api/stats/mail", headers=auth("enfant")).status_code == 403


def test_stats_count_actions(client):
    before = client.get("/api/stats/mail?days=1", headers=auth("admin")).json()
    d = by_cat(client, "repondre", "paul")
    client.post(f"/api/decisions/{d['id']}/send", headers=auth("paul"), json={"body": "Oui", "confirm": True})
    client.post(f"/api/decisions/{by_cat(client, 'info')['id']}/ignore", headers=auth("admin"))
    after = client.get("/api/stats/mail?days=1", headers=auth("admin")).json()
    assert after["sent"] == before["sent"] + 1 and after["ignored"] == before["ignored"] + 1
    assert after["est_minutes_saved"] == round(after["auto_sorted"] * 0.5 + after["sent"] * 3)


def test_dashboard_additions(client):
    d = client.get("/api/dashboard", headers=auth("paul")).json()
    assert [b["label"] for b in d["bills"]] == ["Électricité", "Assurance auto"] and d["bills"][0]["amount"] == 84.2
    assert d["decisions_count"] == 7 and d["conflicts"] and all(c["date"] <= "2026-12-07" for c in d["conflicts"])
    assert client.get("/api/dashboard", headers=auth("claire")).json()["decisions_count"] == 3
    assert client.get("/api/dashboard", headers=auth("admin")).json()["decisions_count"] == 10
    e = client.get("/api/dashboard", headers=auth("ecran")).json()
    assert e["decisions_count"] == 10 and isinstance(e["bills"], list)
    k = client.get("/api/dashboard", headers=auth("enfant")).json()
    assert k["decisions_count"] == 0 and k["bills"] == d["bills"]
    assert not any(isinstance(v, dict) and "draft" in v for v in e.values())


# ------------------------------------------------------------------ connectors
def test_caldav_add_event():
    class Cal:
        def __init__(self, name):
            self.name, self.saved = name, []

        def save_event(self, ical):
            self.saved.append(ical)

    class Client:
        def __init__(self, cals):
            self.cals = cals

        def principal(self):
            return self

        def calendars(self):
            return self.cals

    tasks, famille = Cal("Tâches"), Cal("Famille")
    store = CalDavCalendarStore(Client([tasks, Cal("Pro"), famille]))
    ev = store.add_event("Dentiste", "2026-12-10T14:30:00+01:00", None, "Cabinet")
    assert ev["calendar"] == "Famille" and ev["end"] == "2026-12-10T15:30:00+01:00" and not tasks.saved
    assert "SUMMARY:Dentiste" in famille.saved[0] and "LOCATION:Cabinet" in famille.saved[0]
    with pytest.raises(ConnectorError):
        CalDavCalendarStore(Client([tasks])).add_event("x", "2026-12-10")


def test_paperless_upload_creates_tag_and_posts_document():
    seen = []

    def handler(req: httpx.Request):
        seen.append((req.method, req.url.path, req.content))
        if req.url.path == "/api/tags/" and req.method == "GET":
            return httpx.Response(200, json={"results": [{"id": 1, "name": "factures"}], "next": None})
        if req.url.path == "/api/tags/":
            return httpx.Response(201, json={"id": 7, "name": "à vérifier"})
        return httpx.Response(200, text='"task-uuid"')

    p = PaperlessStore("http://p.local", "TOK", transport=httpx.MockTransport(handler))
    out = p.upload("a.pdf", b"%PDF-1.4", "Attestation", ["à vérifier"])
    assert out == {"uploaded": True, "task": "task-uuid"}
    post = seen[-1]
    assert post[:2] == ("POST", "/api/documents/post_document/") and b'name="tags"' in post[2] and b"\r\n7\r\n" in post[2]
    assert b"%PDF-1.4" in post[2]


def test_config_defaults():
    from app.config import load_settings
    s = load_settings({"SB_MAIL_POLL_MIN": "10", "SB_CHILDCARE_DEFAULT_TIMES": "08:15,17:45"})
    assert s.mail_poll_min == 10 and s.childcare_default_times == "08:15,17:45"
    assert load_settings({}).mail_poll_min == 30 and load_settings({"SB_MAIL_POLL_MIN": "x"}).mail_poll_min == 30


def test_send_refuses_unfinished_placeholder(client, admin):
    d = next(x for x in client.get("/api/decisions", headers=admin).json() if x["category"] == "repondre")
    r = client.post(f"/api/decisions/{d['id']}/send", headers=admin,
                    json={"body": "Bonjour, nous serons [à compléter] dimanche.", "confirm": True})
    assert r.status_code == 422 and "compléter" in r.json()["detail"]
