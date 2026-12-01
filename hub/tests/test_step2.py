"""Étape 2 : météo + tenue, menu Table & Panier, stocks."""
from datetime import datetime

import httpx
import pytest
from fastapi.testclient import TestClient

from app.connectors.base import ConnectorError
from app.connectors.tableetpanier import TablePanierMenu
from app.connectors.weather import OpenMeteoWeather, describe
from app.main import create_app
from app.timeutil import TZ
from conftest import NOW, make_settings

NOW_DAY = datetime(2026, 12, 1, 10, 0, tzinfo=TZ)


def payload(temp=8, rain=None, wind=10, code=3):
    """Open-Meteo-like response for 2026-12-01 and 2026-12-02 (48 h)."""
    times = [f"2026-12-0{d}T{h:02d}:00" for d in (1, 2) for h in range(24)]
    rain = rain or {}
    return {"hourly": {"time": times, "temperature_2m": [temp] * 48,
                       "precipitation_probability": [rain.get(t, 10) for t in times],
                       "weathercode": [code] * 48, "wind_speed_10m": [wind] * 48},
            "daily": {"time": ["2026-12-01", "2026-12-02"], "temperature_2m_min": [3.2, 1.0],
                      "temperature_2m_max": [9.6, 7.4]}}


def weather(data, calls=None, timer=None):
    def handler(req: httpx.Request):
        if calls is not None:
            calls.append(req)
        return httpx.Response(200, json=data)
    return OpenMeteoWeather(transport=httpx.MockTransport(handler), timer=timer or (lambda: 0.0))


def test_weather_shape_and_params():
    calls = []
    f = weather(payload(rain={"2026-12-01T16:00": 80}), calls).forecast(NOW_DAY)
    q = calls[0].url.params
    assert q["latitude"] == "49.2583" and q["longitude"] == "4.0317" and q["timezone"] == "Europe/Paris"
    assert "weathercode" in q["hourly"] and "wind_speed_10m" in q["hourly"]
    assert f["now"] == {"temp": 8, "code": 3, "label": "Couvert", "icon_key": "nuage"}
    assert f["today"] == {"min": 3, "max": 10, "rain_max": 80}
    assert f["tomorrow"]["min"] == 1 and f["tomorrow"]["rain_max"] == 10
    assert [h["hour"] for h in f["hourly_next"]] == list(range(11, 23)) and f["hourly_next"][5]["rain"] == 80
    assert f["advice"] == ["Parapluie (pluie vers 16 h)", "Manteau"]


@pytest.mark.parametrize("kw,expected", [
    (dict(temp=2), ["Bonnet, gants, manteau chaud"]),
    (dict(temp=5), ["Manteau"]), (dict(temp=12), ["Manteau"]), (dict(temp=18), []),
    (dict(temp=28), ["Casquette, crème solaire, gourde"]),
    (dict(temp=18, wind=55), ["Vent fort"]),
])
def test_weather_advice_rules(kw, expected):
    assert weather(payload(**kw)).forecast(NOW_DAY)["advice"] == expected


def test_rain_outside_day_hours_ignored():
    assert weather(payload(temp=18, rain={"2026-12-01T21:00": 90, "2026-12-01T06:00": 90})).forecast(NOW_DAY)["advice"] == []


def test_weather_cache_30_min():
    calls, clock = [], [0.0]
    w = weather(payload(), calls, timer=lambda: clock[0])
    w.forecast(NOW_DAY); clock[0] = 1700; w.forecast(NOW_DAY)
    assert len(calls) == 1
    clock[0] = 1900; w.forecast(NOW_DAY)
    assert len(calls) == 2


def test_weather_failure_is_connector_error():
    w = OpenMeteoWeather(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    with pytest.raises(ConnectorError):
        w.forecast(NOW_DAY)


def test_wmo_labels():
    assert describe(0) == ("Ciel dégagé", "soleil") and describe(63)[1] == "pluie" and describe(73)[1] == "neige"
    assert describe(95)[1] == "orage" and describe(45)[1] == "brouillard" and describe(999)[1] == "nuage"


MENU = {"household": "Maison", "people": 3, "updated": "2026-11-30", "week_index": 48,
        "days": [{"day": "Mardi", "index": 1, "meals": {"m": None, "d": {"title": "Pâtes", "img": None}, "s": None}}],
        "today": {"index": 1, "meals": {"m": None, "d": {"title": "Pâtes au pesto", "img": "x.jpg"}, "s": {"title": "Soupe", "img": None}}},
        "tomorrow": {"index": 2, "meals": {"m": None, "d": None, "s": {"title": "Omelette", "img": None}}}}


def menu(handler, **kw):
    return TablePanierMenu("https://tp.example/", "SECRET", transport=httpx.MockTransport(handler), **kw)


def test_menu_titles_auth_and_cache():
    calls, clock = [], [0.0]

    def handler(req):
        calls.append(req)
        return httpx.Response(200, json=MENU)
    m = menu(handler, timer=lambda: clock[0])
    out = m.menu()
    assert out == {"today": {"d": "Pâtes au pesto", "s": "Soupe"}, "tomorrow": {"d": None, "s": "Omelette"},
                   "link": "https://tp.example"}
    assert calls[0].url.path == "/api/menu" and calls[0].headers["authorization"] == "Bearer SECRET"
    clock[0] = 800; m.menu()
    assert len(calls) == 1
    clock[0] = 1000; m.menu()
    assert len(calls) == 2


def test_menu_401_message():
    with pytest.raises(ConnectorError, match="Jeton Table & Panier invalide"):
        menu(lambda r: httpx.Response(401)).menu()


def test_menu_unreachable():
    def boom(req):
        raise httpx.ConnectError("x")
    with pytest.raises(ConnectorError, match="injoignable"):
        menu(boom).menu()


class Broken:
    def menu(self):
        raise ConnectorError("Jeton Table & Panier invalide")

    def forecast(self, now):
        raise ConnectorError("Météo indisponible pour le moment.")


@pytest.fixture
def api():
    app = create_app(make_settings(), clock=lambda: NOW)
    return app, TestClient(app)


def test_dashboard_demo_blocks(api, enfant):
    _, c = api
    d = c.get("/api/dashboard", headers=enfant).json()
    assert d["weather"]["now"]["icon_key"] and d["weather"]["advice"]
    assert d["menu"]["today"]["d"] and d["menu"]["tomorrow"]["s"] and d["menu"]["link"]
    assert [s["name"] for s in d["stocks_low"]] == ["Couches taille 5"] and d["stocks_low"][0]["level"] == "bas"
    assert not any("Météo" in w or "Menu" in w for w in d["warnings"])


def test_dashboard_connector_failures_become_warnings(api, enfant):
    app, c = api
    app.state.ctx.weather = Broken()
    app.state.ctx.menu = Broken()
    d = c.get("/api/dashboard", headers=enfant)
    assert d.status_code == 200
    body = d.json()
    assert body["weather"] is None and body["menu"] is None
    assert any("Jeton Table & Panier invalide" in w for w in body["warnings"])
    assert any("Météo" in w for w in body["warnings"])


def test_stocks_roles(api, adulte, enfant):
    _, c = api
    assert len(c.get("/api/stocks", headers=enfant).json()) == 5
    assert c.post("/api/stocks", headers=enfant, json={"name": "Sel", "category": "Épicerie"}).status_code == 403
    assert c.post("/api/stocks", headers=adulte, json={"name": "Sel", "category": "Autre"}).status_code == 422
    r = c.post("/api/stocks", headers=adulte, json={"name": "Sel", "category": "Épicerie"})
    assert r.status_code == 200 and r.json()["level"] == "ok"
    assert c.post("/api/stocks", headers=adulte, json={"name": "sel", "category": "Épicerie"}).status_code == 409
    assert c.delete(f"/api/stocks/{r.json()['id']}", headers=enfant).status_code == 403
    assert c.delete(f"/api/stocks/{r.json()['id']}", headers=adulte).status_code == 200
    assert c.delete("/api/stocks/999", headers=adulte).status_code == 404


def test_stock_level_auto_adds_once_accent_insensitive(api, enfant, adulte):
    _, c = api
    items = {s["name"]: s["id"] for s in c.get("/api/stocks", headers=enfant).json()}
    c.post("/api/shopping", headers=enfant, json={"items": ["  CAFE "]})  # already there, other case/accents
    r = c.post(f"/api/stocks/{items['Café']}/level", headers=enfant, json={"level": "bas"})
    assert r.json()["level"] == "bas" and r.json()["added_to_shopping"] is False
    assert [i["title"] for i in c.get("/api/shopping", headers=enfant).json()].count("Café") == 0
    r = c.post(f"/api/stocks/{items['Lait de croissance']}/level", headers=enfant, json={"level": "vide"})
    assert r.json()["added_to_shopping"] is True
    c.post(f"/api/stocks/{items['Lait de croissance']}/level", headers=enfant, json={"level": "bas"})
    titles = [i["title"] for i in c.get("/api/shopping", headers=enfant).json()]
    assert titles.count("Lait de croissance") == 1
    low = c.get("/api/dashboard", headers=enfant).json()["stocks_low"]
    assert {s["name"]: s["in_shopping"] for s in low}["Lait de croissance"] is True
    assert c.post(f"/api/stocks/{items['Café']}/level", headers=enfant, json={"level": "nope"}).status_code == 422


def test_stock_without_auto_add(api, adulte, enfant):
    _, c = api
    s = c.post("/api/stocks", headers=adulte, json={"name": "Bougies", "category": "Ménager", "auto_add": False}).json()
    r = c.post(f"/api/stocks/{s['id']}/level", headers=enfant, json={"level": "vide"})
    assert r.json()["added_to_shopping"] is False
    assert "Bougies" not in [i["title"] for i in c.get("/api/shopping", headers=enfant).json()]


def test_ecran_can_mark_low(adulte):
    s = make_settings(users=make_settings().users | {"tok-ecran": ("cuisine", "ecran")})
    c = TestClient(create_app(s, clock=lambda: NOW))
    h = {"Authorization": "Bearer tok-ecran"}
    sid = c.get("/api/stocks", headers=h).json()[0]["id"]
    assert c.post(f"/api/stocks/{sid}/level", headers=h, json={"level": "bas"}).status_code == 200
    assert c.post("/api/stocks", headers=h, json={"name": "X", "category": "Bébé"}).status_code == 403
