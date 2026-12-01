import pathlib
import smtplib
from datetime import date

from fastapi.testclient import TestClient

from app.config import load_settings
from app.connectors.base import ConnectorError
from app.main import create_app
from app.scheduler import run_checks, run_daily
from conftest import NOW, auth, make_settings


def test_health_public(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["demo"] is True and "version" in r.json()


def test_auth_required_and_invalid(client):
    r = client.get("/api/me")
    assert r.status_code == 401 and "Authentification" in r.json()["detail"]
    r = client.get("/api/me", headers={"Authorization": "Bearer nope"})
    assert r.status_code == 401 and "invalide" in r.json()["detail"]


def test_me(client, admin, enfant):
    assert client.get("/api/me", headers=admin).json() == {"name": "papa", "role": "admin"}
    assert client.get("/api/me", headers=enfant).json()["role"] == "enfant"


def test_demo_default_token():
    s = load_settings({"SB_DEMO": "1", "SB_SCHEDULER": "0"})
    c = TestClient(create_app(s))
    r = c.get("/api/me", headers={"Authorization": "Bearer demo"})
    assert r.json()["role"] == "admin"


def test_no_default_token_outside_demo():
    s = load_settings({"SB_DATA_DIR": "/tmp/sb-test-nodemo", "SB_SCHEDULER": "0"})
    c = TestClient(create_app(s))
    assert c.get("/api/me", headers={"Authorization": "Bearer demo"}).status_code == 401


def test_roles_matrix(client, adulte, enfant):
    for path in ("/api/mails", "/api/documents", "/api/documents/expiring", "/api/house/maintenance", "/api/trips"):
        r = client.get(path, headers=enfant)
        assert r.status_code == 403, path
        assert "refusé" in r.json()["detail"]
        assert client.get(path, headers=adulte).status_code == 200, path
    assert client.get("/api/house/items", headers=enfant).status_code == 200
    assert client.post("/api/house/items", headers=enfant, json={"name": "x"}).status_code == 403
    assert client.post("/api/house/items", headers=adulte, json={"name": "Four"}).status_code == 200


def test_child_limits(client, enfant, adulte):
    assert client.post("/api/shopping", headers=enfant, json={"items": ["Miel"]}).status_code == 200
    r = client.post("/api/tasks", headers=enfant, json={"title": "Ranger ma chambre"})
    assert r.status_code == 200
    tid = r.json()["id"]
    assert client.post("/api/tasks", headers=enfant, json={"title": "x", "list": "Rappels"}).status_code == 403
    assert client.post(f"/api/tasks/{tid}/done", headers=enfant).json()["done"] is True
    other = client.post("/api/tasks", headers=adulte, json={"title": "Tâche des parents"}).json()["id"]
    assert client.post(f"/api/tasks/{other}/done", headers=enfant).status_code == 403


def test_today_demo(client, enfant, admin):
    t = client.get("/api/today", headers=admin).json()
    assert t["date"] == "2026-12-01" and t["warnings"] == []
    for key in ("events", "tasks_due", "reminders", "shopping_count", "mails_actionable",
                "expiring_docs", "maintenance_due"):
        assert key in t
    assert t["shopping_count"] == 6 and t["mails_actionable"] >= 3
    assert any("Passeport" in d["title"] and d["sensitive"] for d in t["expiring_docs"])
    assert any("chaudière" in m["title"] for m in t["maintenance_due"])
    kid = client.get("/api/today", headers=enfant).json()
    assert kid["mails_actionable"] == 0 and kid["expiring_docs"] == []


def test_demo_data_shape(client, adulte):
    mails = client.get("/api/mails", headers=adulte).json()
    assert {m["account"] for m in mails} == {"univ", "gmail", "hotmail"}
    docs = client.get("/api/documents/expiring?days=60", headers=adulte).json()
    assert docs[0]["expires"] == "2027-01-15"
    assert client.get("/api/trips", headers=adulte).json()[0]["destination"].startswith("Lisbonne")
    assert len(client.get("/api/calendar?days=7", headers=adulte).json()) >= 4
    assert client.get("/api/documents?q=passeport", headers=adulte).json()[0]["tags"]


def test_connector_failure_gives_warnings(app, client, admin):
    class Broken:
        def __getattr__(self, name):
            def fail(*a, **k):
                raise ConnectorError("Nextcloud est injoignable.")
            return fail

    app.state.ctx.tasks = Broken()
    app.state.ctx.docs = Broken()
    r = client.get("/api/today", headers=admin)
    assert r.status_code == 200
    body = r.json()
    assert body["tasks_due"] == [] and body["expiring_docs"] == [] and body["shopping_count"] == 0
    assert any("Tâches" in w for w in body["warnings"]) and any("Documents" in w for w in body["warnings"])
    assert body["events"]  # healthy connectors still answer
    assert client.get("/api/sync", headers=admin).status_code == 200


def test_unexpected_exception_also_warns(app, client, admin):
    class Weird:
        def list_events(self, *a):
            raise ValueError("boom")
    app.state.ctx.calendar = Weird()
    body = client.get("/api/today", headers=admin).json()
    assert body["events"] == [] and any("Agenda" in w for w in body["warnings"])


def test_commands_dry_run_vs_execute(client, admin):
    before = len(client.get("/api/tasks?list=Rappels", headers=admin).json())
    text = "Rappelle-moi demain à 9h d'appeler le garage"
    r = client.post("/api/commands", headers=admin, json={"text": text}).json()
    assert r["intent"] == "rappel.creer" and r["executed"] is False and "preview" in r
    assert len(client.get("/api/tasks?list=Rappels", headers=admin).json()) == before
    r = client.post("/api/commands", headers=admin, json={"text": text, "dry_run": False}).json()
    assert r["executed"] is True and r["result"]["task"]["list"] == "Rappels"
    assert len(client.get("/api/tasks?list=Rappels", headers=admin).json()) == before + 1


def test_shopping_command_executes_directly(client, admin):
    r = client.post("/api/commands", headers=admin, json={"text": "Ajoute du miel et du thé aux courses"}).json()
    assert r["executed"] is True and len(r["result"]["added"]) == 2
    titles = [i["title"] for i in client.get("/api/shopping", headers=admin).json()]
    assert "Miel" in titles and "Thé" in titles


def test_unknown_and_note_commands(client, admin):
    r = client.post("/api/commands", headers=admin, json={"text": "blabla", "dry_run": False}).json()
    assert r["intent"] == "inconnu" and r["executed"] is False
    r = client.post("/api/commands", headers=admin, json={"text": "Note : code portail 1234", "dry_run": False}).json()
    assert r["executed"] and r["result"]["note"]["sensitive"] is True


def test_child_cannot_execute_reminder(client, enfant):
    r = client.post("/api/commands", headers=enfant, json={"text": "Rappelle-moi demain de x", "dry_run": False})
    assert r.status_code == 403
    r = client.post("/api/commands", headers=enfant, json={"text": "Rappelle-moi demain de x"})
    assert r.status_code == 200 and r.json()["executed"] is False  # preview is fine
    r = client.post("/api/commands", headers=enfant, json={"text": "Tâche : ranger", "dry_run": False})
    assert r.status_code == 200 and r.json()["executed"] is True


def test_shopping_links(client, enfant):
    item = client.get("/api/shopping", headers=enfant).json()[0]
    urls = [l["url"] for l in item["links"]]
    assert any(u.startswith("https://www.google.com/search?tbm=shop&q=") for u in urls)
    assert len(urls) >= 2


def test_drafts_saved_never_sent(app, client, adulte, monkeypatch):
    def forbidden(*a, **k):
        raise AssertionError("smtplib must never be used")
    monkeypatch.setattr(smtplib.SMTP, "__init__", forbidden)
    monkeypatch.setattr(smtplib.SMTP_SSL, "__init__", forbidden)
    r = client.post("/api/mails/gmail/1/draft", headers=adulte, json={"instructions": "Oui, nous venons"})
    assert r.status_code == 200
    body = r.json()
    assert body["saved"] is True and body["provider"] == "none" and "Cordialement" in body["draft"]
    box = app.state.ctx.mailboxes["gmail"]
    assert len(box.drafts) == 1 and box.drafts[0]["in_reply_to"].startswith("<demo-gmail")
    assert client.post("/api/mails/nope/1/draft", headers=adulte, json={}).status_code == 404
    assert client.post("/api/mails/gmail/1/draft", headers=auth("enfant"), json={}).status_code == 403


def test_no_smtp_in_sources():
    """SMTP lives only in the IMAP connector, and is reached only through mailflow.send_decision."""
    root = pathlib.Path(__file__).resolve().parent.parent / "app"
    for f in root.rglob("*.py"):
        src = f.read_text()
        if f.name != "imap_mail.py":
            assert "smtplib" not in src and "sendmail" not in src and "send_message" not in src, f
        if f.name not in ("imap_mail.py", "mailflow.py"):
            assert "send_reply" not in src, f


def test_sensitive_draft_not_sent_to_claude(app, client, adulte):
    calls = []

    class Cloud:
        def complete(self, p, s=""):
            calls.append(p)
            return "cloud"

    app.state.ctx.router.claude = Cloud()
    app.state.ctx.mailboxes["gmail"]._mails[0]["body"] = "Voici mon passeport et mon IBAN"
    body = client.post("/api/mails/gmail/1/draft", headers=adulte, json={}).json()
    assert calls == [] and body["provider"] == "none"
    client.post("/api/mails/gmail/2/draft", headers=adulte, json={})
    assert len(calls) == 1  # normal mail may use Claude


def test_maintenance_next_due_recompute(client, adulte):
    items = client.get("/api/house/maintenance", headers=adulte).json()
    chaud = next(m for m in items if m["title"] == "Entretien chaudière")
    assert chaud["every_days"] == 365
    r = client.post(f"/api/house/maintenance/{chaud['id']}/done", headers=adulte).json()
    assert r["last_done"] == "2026-12-01" and r["next_due"] == "2027-12-01"
    assert client.post("/api/house/maintenance/9999/done", headers=adulte).status_code == 404


def test_maintenance_create_computes_next_due(client, adulte):
    r = client.post("/api/house/maintenance", headers=adulte,
                    json={"title": "Ramonage", "every_days": 180, "last_done": "2026-10-01"}).json()
    assert r["next_due"] == str(date(2026, 10, 1).fromordinal(date(2026, 10, 1).toordinal() + 180))
    r = client.post("/api/house/maintenance", headers=adulte, json={"title": "Filtre", "every_days": 30}).json()
    assert r["next_due"] == "2026-12-31"
    assert client.post("/api/house/maintenance", headers=adulte, json={"title": "x", "every_days": 0}).status_code == 422


def test_trip_checklist(client, adulte):
    t = client.post("/api/trips", headers=adulte, json={"title": "Week-end", "destination": "Lyon"}).json()
    r = client.post(f"/api/trips/{t['id']}/checklist", headers=adulte).json()
    assert {c["category"] for c in r["checklist"]} == {"papiers", "santé", "maison", "valise"}
    assert client.post("/api/trips/999/checklist", headers=adulte).status_code == 404


def test_security_headers_and_no_cors(client):
    r = client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff" and "referrer-policy" in r.headers
    assert "access-control-allow-origin" not in r.headers


def test_static_served_when_web_dir_exists(tmp_path):
    (tmp_path / "index.html").write_text("<h1>Hub</h1>")
    c = TestClient(create_app(make_settings(web_dir=tmp_path), clock=lambda: NOW))
    assert "Hub" in c.get("/").text and c.get("/api/health").status_code == 200


def test_sync_snapshot(client, admin, enfant):
    s = client.get("/api/sync", headers=admin).json()
    assert {"today", "tasks", "shopping", "calendar", "mails", "documents", "trips"} <= set(s)
    k = client.get("/api/sync", headers=enfant).json()
    assert "mails" not in k and "documents" not in k


def test_scheduler_alerts_once(app):
    ctx = app.state.ctx
    first = run_checks(ctx)
    assert any(a.startswith("doc:1:") for a in first["alerts"])  # passport at 45 days -> 60d threshold
    assert any(a.startswith("maint:") for a in first["alerts"])  # house maintenance overdue
    assert run_checks(ctx)["alerts"] == []  # no duplicates
    assert ctx.notifier.sent
    assert run_daily(ctx)["digest"] == "2026-12-01"


def test_ntfy_sends_token():
    """ntfy receives the bearer token (server is deny-all by default)."""
    import httpx
    from app.connectors.notifier import NtfyNotifier
    seen = {}

    def handler(req):
        seen["auth"] = req.headers.get("authorization")
        return httpx.Response(200)
    NtfyNotifier("http://ntfy", "t", transport=httpx.MockTransport(handler), token="abc").send("Titre", "corps")
    assert seen["auth"] == "Bearer abc"


def test_shopping_done_route(client, enfant):
    item = next(i for i in client.get("/api/shopping", headers=enfant).json() if not i["done"])
    r = client.post(f"/api/shopping/{item['id']}/done", headers=enfant)
    assert r.status_code == 200
    assert client.post("/api/shopping/inconnu/done", headers=enfant).status_code == 404


def test_ecran_role_is_limited(app, client):
    app.state.ctx.settings.users["tok-ecran"] = ("Écran cuisine", "ecran")
    h = {"Authorization": "Bearer tok-ecran"}
    today = client.get("/api/today", headers=h).json()
    assert today["mails_actionable"] == 0 and today["expiring_docs"] == []
    assert client.get("/api/mails", headers=h).status_code == 403
    assert client.get("/api/documents", headers=h).status_code == 403
    r = client.post("/api/commands", headers=h, json={"text": "Note : code portail 1234", "dry_run": False})
    assert r.status_code == 403


def test_caldav_url_selection():
    from app.connectors.caldav_store import caldav_url
    assert caldav_url("https://cloud.x/", "") == "https://cloud.x/remote.php/dav"
    assert caldav_url("https://cloud.x", "http://radicale:5232/") == "http://radicale:5232/"
    assert caldav_url("", "") == ""


def test_dashboard_overview(app, client, admin):
    d = client.get("/api/dashboard", headers=admin).json()
    for k in ("events", "tasks", "reminders", "shopping", "maintenance", "renewals", "trips", "mails_actionable"):
        assert k in d
    assert set(d["tasks"]) == {"late", "today", "week", "no_date"}
    assert d["shopping"] and isinstance(d["shopping"][0], str)


def test_dashboard_shared_screen_hides_details(app, client):
    app.state.ctx.settings.users["tok-ecran"] = ("Écran", "ecran")
    d = client.get("/api/dashboard", headers={"Authorization": "Bearer tok-ecran"}).json()
    assert all(set(r) == {"title", "expires"} for r in d["renewals"])  # no link to the document
    assert isinstance(d["mails_actionable"], int)
    app.state.ctx.settings.users["tok-enfant2"] = ("Léo", "enfant")
    k = client.get("/api/dashboard", headers={"Authorization": "Bearer tok-enfant2"}).json()
    assert k["renewals"] == [] and k["trips"] == [] and k["mails_actionable"] == 0
