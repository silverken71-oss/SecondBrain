import icalendar
from fastapi.testclient import TestClient

from app.config import Settings, load_settings, parse_users
from app.connectors.caldav_store import CalDavTaskStore, build_vtodo
from app.family import PALETTE, event_who, parse_family, task_who
from app.main import create_app
from tests.conftest import NOW, auth, make_settings
from tests.test_connectors import FakeCal, FakeClient, FakeTodo

FAM = parse_family("Paul,Claire,Léa")


def test_family_env_and_palette():
    assert [m["color"] for m in FAM] == list(PALETTE[:3])
    assert FAM[2] == {"name": "Léa", "color": PALETTE[2], "initial": "L", "kind": "adult"}
    assert parse_family("Paul,Léa:#112233:enfant,Zoé:enfant")[1]["kind"] == "child"
    assert [m["kind"] for m in parse_family("", {"t": ("lea", "enfant"), "u": ("papa", "adulte")})] == ["child", "adult"]
    f = parse_family("Zoé:#112233, Max")
    assert f[0]["color"] == "#112233" and f[1]["color"] == PALETTE[1] and f[0]["initial"] == "Z"
    assert load_settings({"SB_FAMILY": "A,B"}).family_members[1]["name"] == "B"


def test_family_defaults_from_users_and_demo():
    users = parse_users("papa:admin:a,maman:adulte:b,lea:enfant:c,tv:ecran:d")
    assert [m["name"] for m in parse_family("", users)] == ["Papa", "Maman", "Lea"]
    assert [m["name"] for m in Settings(demo=True).family_members] == ["Paul", "Claire", "Léa"]


def test_who_matching():
    assert task_who(FAM, ["lea"], "x") == "Léa"
    assert task_who(FAM, [], "Ranger (LÉA)") == "Léa"
    assert task_who(FAM, [], "Inscrire Léa") is None
    assert event_who(FAM, "Paul", "x") == "Paul"
    assert event_who(FAM, "Famille", "Dentiste de Claire") == "Claire"
    assert event_who(FAM, "Famille", "Cours de natation") is None


def test_caldav_who_roundtrip():
    ical = build_vtodo("x", None, False, "u", ["Paul"])
    assert icalendar.Calendar.from_ical(ical).walk("VTODO")[0]["CATEGORIES"]
    cal = FakeCal("Tâches")
    cal.items = [FakeTodo(ical), FakeTodo(build_vtodo("Faire (Léa)", None, False))]
    store = CalDavTaskStore(FakeClient([cal]), FAM)
    got = store.list_tasks("Tâches")
    assert [t["who"] for t in got] == ["Paul", "Léa"] and got[0]["categories"] == ["Paul"]
    assert store.add_task("y", None, "Tâches", who="Claire")["who"] == "Claire"


def test_dashboard_family_and_who(client, admin):
    d = client.get("/api/dashboard", headers=admin).json()
    assert [m["name"] for m in d["family"]] == ["Paul", "Claire", "Léa"]
    tasks = [t for g in d["tasks"].values() for t in g]
    assert {t["who"] for t in tasks} >= {"Paul", "Claire", "Léa", None}
    assert any(e["who"] == "Léa" for e in d["events"])
    assert client.get("/api/family", headers=admin).json() == d["family"]
    assert client.get("/api/sync", headers=admin).json()["family"] == d["family"]
    assert client.get("/api/family", headers=auth("enfant")).status_code == 200


def test_post_task_who(client, admin):
    r = client.post("/api/tasks", headers=admin, json={"title": "Aspirer", "who": "claire"})
    assert r.status_code == 200 and r.json()["who"] == "Claire"
    r = client.post("/api/tasks", headers=admin, json={"title": "Aspirer", "who": "Zorro"})
    assert r.status_code == 422 and "famille" in r.json()["detail"]
    assert client.post("/api/tasks", headers=admin, json={"title": "Aspirer"}).json()["who"] is None


def cmd(client, admin, text, dry=True):
    return client.post("/api/commands", headers=admin, json={"text": text, "dry_run": dry}).json()


def test_commands_assignee(client, admin):
    r = cmd(client, admin, "Léa doit ranger sa chambre demain")
    assert r["intent"] == "tache.creer" and r["params"]["who"] == "Léa"
    assert r["params"]["title"] == "Ranger sa chambre" and r["params"]["due"]
    assert r["preview"].endswith("(pour Léa)")
    r = cmd(client, admin, "Sortir les poubelles ce soir pour Paul", dry=False)
    assert r["params"]["title"].startswith("Sortir les poubelles") and "pour" not in r["params"]["title"] and r["result"]["task"]["who"] == "Paul"
    r = cmd(client, admin, "Paul : appeler le plombier")
    assert r["params"] == {"title": "Appeler le plombier", "due": None, "who": "Paul"}
    r = cmd(client, admin, "Tâche : acheter un cadeau pour Noël")
    assert "who" not in r["params"] and r["params"]["title"].endswith("pour Noël")
    r = cmd(client, admin, "Ajoute du lait pour Paul aux courses")
    assert r["intent"] == "courses.ajouter" and "who" not in r["params"]
