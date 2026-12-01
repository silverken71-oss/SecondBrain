from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.timeutil import TZ
from conftest import NOW, auth, make_settings  # NOW = Tuesday 2026-12-01 10:00


class Clock:
    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock(NOW)


@pytest.fixture
def kc(clock):
    s = make_settings(users=make_settings().users | {"tok-ecran": ("ecran", "ecran")})
    return TestClient(create_app(s, clock=clock))


def test_family_kinds(kc, admin):
    kinds = {m["name"]: m["kind"] for m in kc.get("/api/family", headers=admin).json()}
    assert kinds == {"Paul": "adult", "Claire": "adult", "Léa": "child"}


def test_childcare_pattern_and_exception(kc, admin, enfant):
    rows = kc.get("/api/childcare?days=7", headers=enfant).json()
    assert [r["date"] for r in rows] == ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-07"]
    assert all(r["place"] == "Crèche" and r["child"] == "Léa" for r in rows)  # weekend omitted
    tue, wed = rows[0], rows[1]
    assert tue["drop_by"] == "Claire" and tue["pick_by"] == "Paul" and not tue["exception"]  # Tue = weekday 1
    assert wed["exception"] and wed["pick_by"] == "Claire" and wed["drop_by"] == "Paul"  # override pick only
    # exception on a weekend creates an entry; deleting restores the pattern
    r = kc.post("/api/childcare/exception", headers=admin,
                json={"date": "2026-12-05", "child": "Léa", "drop_by": "paul", "place": "Nounou"})
    assert r.status_code == 200
    sat = [x for x in kc.get("/api/childcare?days=7", headers=admin).json() if x["date"] == "2026-12-05"]
    assert sat[0]["drop_by"] == "Paul" and sat[0]["place"] == "Nounou" and sat[0]["exception"]
    assert kc.delete("/api/childcare/exception?date=2026-12-05&child=Léa", headers=admin).status_code == 200
    assert kc.delete("/api/childcare/exception?date=2026-12-05&child=Léa", headers=admin).status_code == 404
    # new pattern replaces the old one
    r = kc.put("/api/childcare/pattern", headers=admin, json={"child": "Léa", "days": [
        {"weekday": 1, "drop_by": "Paul", "pick_by": None, "place": "Nounou", "drop_time": "09:00"}]})
    assert r.status_code == 200
    rows = kc.get("/api/childcare?days=7", headers=admin).json()
    assert [(x["date"], x["place"], x["drop_time"]) for x in rows if not x["exception"]] == \
        [("2026-12-01", "Nounou", "09:00")]


def test_childcare_validation_and_roles(kc, adulte, enfant):
    bad = kc.post("/api/childcare/exception", headers=adulte, json={"date": "2026-12-05", "child": "Léa", "drop_by": "Zorro"})
    assert bad.status_code == 422 and "pas un membre" in bad.json()["detail"]
    assert kc.post("/api/childcare/exception", headers=adulte,
                   json={"date": "2026-12-05", "child": "Paul"}).status_code == 422
    assert kc.post("/api/childcare/exception", headers=adulte, json={"date": "demain", "child": "Léa"}).status_code == 422
    assert kc.put("/api/childcare/pattern", headers=adulte, json={"child": "Léa", "days": [
        {"weekday": 9}]}).status_code == 422
    for h in (enfant, auth("ecran")):
        assert kc.post("/api/childcare/exception", headers=h, json={"date": "2026-12-05", "child": "Léa"}).status_code == 403
        assert kc.put("/api/childcare/pattern", headers=h, json={"child": "Léa", "days": []}).status_code == 403


def _lea(kc, h):
    return kc.get("/api/routines", headers=h).json()[0]


def test_routine_toggle_star_once_and_reset(kc, clock, admin):
    lea = _lea(kc, auth("ecran"))
    assert lea["child"] == "Léa" and [r["name"] for r in lea["routines"]] == ["Matin", "Soir"]
    assert [s["icon"] for s in lea["routines"][1]["steps"]] == ["bain", "pyjama", "dents", "histoire", "lit"]
    assert lea["stars_total"] == 0 and lea["goal"] == {"target": 10, "label": "Sortie au parc", "progress": 0, "reached": False}
    rid = lea["routines"][1]["id"]
    sids = [s["id"] for s in lea["routines"][1]["steps"]]
    ecran = auth("ecran")
    for sid in sids[:-1]:
        r = kc.post(f"/api/routines/{rid}/steps/{sid}/toggle", headers=ecran).json()
        assert not r["star_awarded"]
    r = kc.post(f"/api/routines/{rid}/steps/{sids[-1]}/toggle", headers=ecran).json()
    assert r["star_awarded"] and r["stars_week"] == 1 and r["stars_total"] == 1
    assert r["goal"]["progress"] == 1 and r["routines"][1]["all_done"]
    # untick + retick the same day: no second star
    kc.post(f"/api/routines/{rid}/steps/{sids[-1]}/toggle", headers=ecran)
    assert not _lea(kc, ecran)["routines"][1]["all_done"]
    r = kc.post(f"/api/routines/{rid}/steps/{sids[-1]}/toggle", headers=ecran).json()
    assert not r["star_awarded"] and r["stars_total"] == 1
    # next day: steps reset, stars remain, a new star can be earned
    clock.now = NOW + timedelta(days=1)
    lea = _lea(kc, ecran)
    assert not any(s["done"] for s in lea["routines"][1]["steps"]) and lea["stars_total"] == 1
    for sid in sids:
        r = kc.post(f"/api/routines/{rid}/steps/{sid}/toggle", headers=ecran).json()
    assert r["star_awarded"] and r["stars_total"] == 2 and r["stars_week"] == 2
    # next week: weekly counter resets, total stays
    clock.now = NOW + timedelta(days=7)
    assert (_lea(kc, ecran)["stars_week"], _lea(kc, ecran)["stars_total"]) == (0, 2)
    assert kc.post(f"/api/routines/{rid}/steps/999/toggle", headers=ecran).status_code == 404
    assert kc.post("/api/routines/999/steps/1/toggle", headers=ecran).status_code == 404


def test_routine_edit_and_rewards(kc, adulte, enfant):
    body = [{"name": "Matin", "child": "Léa", "steps": [{"label": "Dents", "icon": "dents"}, {"label": "Mains", "icon": "mains"}]}]
    r = kc.put("/api/routines", headers=adulte, json=body)
    assert r.status_code == 200 and len(r.json()[0]["routines"]) == 1  # Soir + old Matin replaced
    assert [s["id"] for s in r.json()[0]["routines"][0]["steps"]] == [1, 2]
    bad = kc.put("/api/routines", headers=adulte, json=[{**body[0], "steps": [{"label": "x", "icon": "licorne"}]}])
    assert bad.status_code == 422 and "pictogramme" in bad.json()["detail"]
    assert kc.put("/api/routines", headers=enfant, json=body).status_code == 403
    assert kc.put("/api/rewards", headers=enfant, json={"child": "Léa", "target": 5, "label": "x"}).status_code == 403
    r = kc.put("/api/rewards", headers=adulte, json={"child": "Léa", "target": 5, "label": "Glace"})
    assert r.json()[0]["goal"]["target"] == 5
    assert kc.put("/api/rewards", headers=adulte, json={"child": "Léa", "target": 5}).status_code == 422
    assert kc.put("/api/rewards", headers=adulte, json={"child": "Léa", "target": 0}).json()[0]["goal"] is None


def test_chore_rotation_and_next_due(kc, clock, adulte):
    chores = {c["title"]: c for c in kc.get("/api/chores", headers=auth("ecran")).json()}
    assert set(chores) == {"Lave-vaisselle", "Sortir les poubelles", "Linge", "Aspirateur", "Courses Drive"}
    assert chores["Lave-vaisselle"]["who"] == "Paul" and chores["Lave-vaisselle"]["days_left"] == 0
    assert chores["Sortir les poubelles"]["next_due"] == "2026-12-01"  # Tuesday
    assert chores["Aspirateur"]["next_due"] == "2026-12-05" and chores["Courses Drive"]["next_due"] == "2026-12-04"
    r = kc.post(f"/api/chores/{chores['Lave-vaisselle']['id']}/done", headers=auth("ecran")).json()
    assert r["who"] == "Claire" and r["next_due"] == "2026-12-02" and r["days_left"] == 1
    r = kc.post(f"/api/chores/{chores['Sortir les poubelles']['id']}/done", headers=auth("enfant")).json()
    assert r["who"] == "Claire" and r["next_due"] == "2026-12-08"
    r = kc.post(f"/api/chores/{chores['Linge']['id']}/done", headers=adulte).json()
    assert r["who"] == "Paul" and r["next_due"] == "2026-12-04"  # every 3 days
    again = kc.post(f"/api/chores/{chores['Lave-vaisselle']['id']}/done", headers=adulte).json()
    assert again["who"] == "Paul"  # wraps around
    assert kc.post("/api/chores/999/done", headers=adulte).status_code == 404


def test_chore_crud_and_roles(kc, adulte, enfant):
    ok = kc.post("/api/chores", headers=adulte, json={"title": "Plantes", "every_days": 7, "rotation": ["paul", "Claire"]})
    assert ok.status_code == 200 and ok.json()["who"] == "Paul" and ok.json()["days_left"] == 0
    assert kc.post("/api/chores", headers=adulte, json={"title": "x", "rotation": ["Paul"]}).status_code == 422
    assert kc.post("/api/chores", headers=adulte,
                   json={"title": "x", "every_days": 2, "weekdays": [1], "rotation": ["Paul"]}).status_code == 422
    r = kc.post("/api/chores", headers=adulte, json={"title": "x", "every_days": 2, "rotation": ["Zorro"]})
    assert r.status_code == 422 and "pas un membre" in r.json()["detail"]
    assert kc.post("/api/chores", headers=enfant, json={"title": "x", "every_days": 2, "rotation": ["Paul"]}).status_code == 403
    assert kc.delete(f"/api/chores/{ok.json()['id']}", headers=enfant).status_code == 403
    assert kc.delete(f"/api/chores/{ok.json()['id']}", headers=adulte).status_code == 200
    assert kc.delete(f"/api/chores/{ok.json()['id']}", headers=adulte).status_code == 404


def test_messages_expiry_and_roles(kc, clock, adulte, admin):
    ecran = auth("ecran")
    assert len(kc.get("/api/messages", headers=ecran).json()) == 2
    r = kc.post("/api/messages", headers=adulte, json={"text": "Pense au pain"})
    m = r.json()
    assert r.status_code == 200 and m["author"] == "maman" and m["color"] == "#FFE45C" and not m["pinned"]
    assert m["expires"].startswith("2026-12-04")
    assert kc.get("/api/messages", headers=ecran).json()[0]["id"] == m["id"]  # newest first
    assert kc.post("/api/messages", headers=ecran, json={"text": "x"}).status_code == 403
    assert kc.post("/api/messages", headers=auth("enfant"), json={"text": "x"}).status_code == 403
    assert kc.post("/api/messages", headers=adulte, json={"text": "x" * 141}).status_code == 422
    assert kc.delete(f"/api/messages/{m['id']}", headers=ecran).status_code == 403
    pin = kc.post("/api/messages", headers=admin, json={"text": "Code portail 1234", "pinned": True}).json()
    clock.now = NOW + timedelta(days=4)
    live = kc.get("/api/messages", headers=ecran).json()
    assert [x["id"] for x in live] == [pin["id"]]  # others expired, pinned stays
    assert kc.delete(f"/api/messages/{pin['id']}", headers=adulte).status_code == 200
    assert kc.get("/api/messages", headers=ecran).json() == []
    assert kc.delete(f"/api/messages/{pin['id']}", headers=adulte).status_code == 404


def test_message_author_color():
    s = make_settings(users={"tok-p": ("Paul", "adulte")})
    c = TestClient(create_app(s, clock=lambda: NOW))
    m = c.post("/api/messages", headers={"Authorization": "Bearer tok-p"}, json={"text": "Salut"}).json()
    assert m["author"] == "Paul" and m["color"] == "#FFE45C"
    c2 = TestClient(create_app(make_settings(family="Paul:#112233,Claire", users={"tok-p": ("paul", "adulte")}),
                               clock=lambda: NOW))
    m = c2.post("/api/messages", headers={"Authorization": "Bearer tok-p"}, json={"text": "Salut"}).json()
    assert m["author"] == "Paul" and m["color"] == "#112233"


def test_load(kc, adulte):
    load = {x["name"]: x for x in kc.get("/api/dashboard", headers=adulte).json()["load"]}
    assert set(load) == {"Paul", "Claire"}  # adults only
    for x in load.values():
        assert x["total"] == x["tasks"] + x["chores"] + x["childcare"]
    # childcare over 7 days: Tue..Mon -> 5 care days, 2 slots each = 10 slots shared
    assert sum(x["childcare"] for x in load.values()) == 10
    n_before = load["Paul"]["tasks"]
    kc.post("/api/tasks", headers=adulte, json={"title": "Appeler la mairie", "who": "Paul", "due": "2026-12-03"})
    kc.post("/api/tasks", headers=adulte, json={"title": "Plus tard", "who": "Paul", "due": "2026-12-30"})
    kc.post("/api/tasks", headers=adulte, json={"title": "Sans date", "who": "Paul"})
    after = {x["name"]: x for x in kc.get("/api/dashboard", headers=adulte).json()["load"]}
    assert after["Paul"]["tasks"] == n_before + 1
    # a chore done now moves to the other assignee and leaves the 7-day window when not due soon
    cid = [c for c in kc.get("/api/chores", headers=adulte).json() if c["title"] == "Aspirateur"][0]["id"]
    assert kc.post(f"/api/chores/{cid}/done", headers=adulte).status_code == 200
    again = {x["name"]: x for x in kc.get("/api/dashboard", headers=adulte).json()["load"]}
    assert again["Paul"]["chores"] + again["Claire"]["chores"] == sum(x["chores"] for x in after.values())


def test_dashboard_keys(kc, enfant):
    for h in (enfant, auth("ecran"), auth("adulte")):
        d = kc.get("/api/dashboard", headers=h).json()
        for key in ("childcare", "routines", "chores", "messages", "load"):
            assert key in d, key
        assert {e["date"] for e in d["childcare"]} == {"2026-12-01", "2026-12-02"}
        assert set(d["childcare"][0]) == {"date", "child", "place", "drop_by", "pick_by", "drop_time", "pick_time",
                                           "exception", "note"}
        assert d["routines"][0]["child"] == "Léa" and set(d["chores"][0]) == {"id", "title", "who", "next_due", "days_left"}
        assert all(c["days_left"] <= 2 for c in d["chores"])
        assert {c["title"] for c in d["chores"]} == {"Lave-vaisselle", "Sortir les poubelles", "Linge"}
        assert len(d["messages"]) <= 3 and d["messages"][0]["author"] in ("Paul", "Claire")
        assert set(d["load"][0]) == {"name", "color", "tasks", "chores", "childcare", "total"}
        assert not any("Lave-vaisselle" in t["title"] for t in d["tasks"]["today"])  # chores are not tasks
