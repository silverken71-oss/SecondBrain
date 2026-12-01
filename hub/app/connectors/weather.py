"""Météo + tenue : Open-Meteo (gratuit, sans clé). Cache 30 min en mémoire.

Un échec réseau lève ConnectorError : le tableau de bord affiche un avertissement, il ne plante jamais.
"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta

import httpx

from .base import ConnectorError

log = logging.getLogger("secondbrain.weather")

URL = "https://api.open-meteo.com/v1/forecast"
CACHE_SECONDS = 30 * 60
DEFAULT_LAT, DEFAULT_LON = 49.2583, 4.0317  # Reims

# Codes météo WMO -> (libellé français, clé d'icône)
_WMO: dict[int, tuple[str, str]] = {
    0: ("Ciel dégagé", "soleil"), 1: ("Plutôt dégagé", "soleil"), 2: ("Partiellement nuageux", "nuage"),
    3: ("Couvert", "nuage"), 45: ("Brouillard", "brouillard"), 48: ("Brouillard givrant", "brouillard"),
    51: ("Bruine légère", "pluie"), 53: ("Bruine", "pluie"), 55: ("Bruine dense", "pluie"),
    56: ("Bruine verglaçante", "pluie"), 57: ("Bruine verglaçante", "pluie"),
    61: ("Pluie faible", "pluie"), 63: ("Pluie", "pluie"), 65: ("Pluie forte", "pluie"),
    66: ("Pluie verglaçante", "pluie"), 67: ("Pluie verglaçante", "pluie"),
    71: ("Neige faible", "neige"), 73: ("Neige", "neige"), 75: ("Neige forte", "neige"), 77: ("Grésil", "neige"),
    80: ("Averses", "pluie"), 81: ("Averses", "pluie"), 82: ("Fortes averses", "pluie"),
    85: ("Averses de neige", "neige"), 86: ("Averses de neige", "neige"),
    95: ("Orage", "orage"), 96: ("Orage et grêle", "orage"), 99: ("Orage et grêle", "orage"),
}


def describe(code: int | None) -> tuple[str, str]:
    """(libellé, icon_key) pour un code WMO ; inconnu -> nuage."""
    return _WMO.get(int(code), ("Météo variable", "nuage")) if code is not None else ("Météo variable", "nuage")


def _num(v, default=0.0) -> float:
    return float(v) if isinstance(v, (int, float)) else default


def build_forecast(raw: dict, now: datetime) -> dict:
    """Pure function: Open-Meteo payload + current Paris time -> dashboard block."""
    hourly = raw.get("hourly") or {}
    times = [datetime.fromisoformat(t) for t in hourly.get("time", [])]
    if not times:
        raise ConnectorError("Météo : réponse inattendue.")
    col = {k: hourly.get(k) or [None] * len(times)
           for k in ("temperature_2m", "precipitation_probability", "weathercode", "wind_speed_10m")}
    local = now.replace(tzinfo=None)
    hour0 = local.replace(minute=0, second=0, microsecond=0)

    def row(i: int) -> dict:
        return {"at": times[i], "temp": col["temperature_2m"][i], "rain": col["precipitation_probability"][i],
                "code": col["weathercode"][i], "wind": col["wind_speed_10m"][i]}

    rows = [row(i) for i in range(len(times))]
    cur = next((r for r in rows if r["at"] == hour0), None) or min(rows, key=lambda r: abs((r["at"] - hour0).total_seconds()))
    label, icon = describe(cur["code"])
    now_block = {"temp": round(_num(cur["temp"])), "code": cur["code"], "label": label, "icon_key": icon}

    daily = raw.get("daily") or {}
    days = daily.get("time", [])

    def day_block(offset: int) -> dict:
        day = (local.date() + timedelta(days=offset)).isoformat()
        i = days.index(day) if day in days else None
        day_rows = [r for r in rows if r["at"].date().isoformat() == day]
        rain = max((_num(r["rain"]) for r in day_rows if 7 <= r["at"].hour <= 19), default=0)
        lo = daily.get("temperature_2m_min", [None] * len(days))[i] if i is not None else None
        hi = daily.get("temperature_2m_max", [None] * len(days))[i] if i is not None else None
        if lo is None and day_rows:
            lo = min(_num(r["temp"]) for r in day_rows)
        if hi is None and day_rows:
            hi = max(_num(r["temp"]) for r in day_rows)
        return {"min": None if lo is None else round(lo), "max": None if hi is None else round(hi),
                "rain_max": round(rain)}

    nxt = [r for r in rows if r["at"] > hour0][:12]
    hourly_next = [{"hour": r["at"].hour, "temp": round(_num(r["temp"])), "rain": round(_num(r["rain"]))} for r in nxt]
    return {"now": now_block, "today": day_block(0), "tomorrow": day_block(1),
            "advice": advice(rows, cur, hour0), "hourly_next": hourly_next}


def advice(rows: list[dict], cur: dict, hour0: datetime) -> list[str]:
    """Conseils de tenue (petit enfant et adultes), règles simples sur les 12 prochaines heures."""
    out: list[str] = []
    ahead = [r for r in rows if hour0 <= r["at"] <= hour0 + timedelta(hours=12)]
    rainy = next((r for r in ahead if r["at"].date() == hour0.date() and 7 <= r["at"].hour <= 19
                  and _num(r["rain"]) >= 50), None)
    if rainy:
        out.append(f"Parapluie (pluie vers {rainy['at'].hour} h)")
    temps = [_num(r["temp"]) for r in ahead] or [_num(cur["temp"])]
    if min(temps) < 5:
        out.append("Bonnet, gants, manteau chaud")
    elif min(temps) <= 12:
        out.append("Manteau")
    if max(temps) > 25:
        out.append("Casquette, crème solaire, gourde")
    if max((_num(r["wind"]) for r in ahead), default=0) > 40:
        out.append("Vent fort")
    return out


class OpenMeteoWeather:
    def __init__(self, lat: float = DEFAULT_LAT, lon: float = DEFAULT_LON,
                 transport: httpx.BaseTransport | None = None, timer=time.monotonic):
        self._params = {"latitude": lat, "longitude": lon, "timezone": "Europe/Paris", "forecast_days": 3,
                        "hourly": "temperature_2m,precipitation_probability,weathercode,wind_speed_10m",
                        "daily": "temperature_2m_min,temperature_2m_max"}
        self._client = httpx.Client(timeout=8, transport=transport)
        self._timer = timer
        self._cache: tuple[float, dict] | None = None

    def forecast(self, now: datetime) -> dict:
        if self._cache is None or self._timer() - self._cache[0] > CACHE_SECONDS:
            try:
                r = self._client.get(URL, params=self._params)
                r.raise_for_status()
                raw = r.json()
            except (httpx.HTTPError, ValueError) as exc:
                log.warning("Open-Meteo: %s", type(exc).__name__)
                raise ConnectorError("Météo indisponible pour le moment.") from exc
            self._cache = (self._timer(), raw)
        return build_forecast(self._cache[1], now)


class DemoWeather:
    """Données statiques plausibles (décembre à Reims)."""

    def forecast(self, now: datetime) -> dict:
        h = now.hour
        return {"now": {"temp": 4, "code": 61, "label": "Pluie faible", "icon_key": "pluie"},
                "today": {"min": 2, "max": 7, "rain_max": 70}, "tomorrow": {"min": 1, "max": 6, "rain_max": 20},
                "advice": ["Parapluie (pluie vers 16 h)", "Bonnet, gants, manteau chaud"],
                "hourly_next": [{"hour": (h + i + 1) % 24, "temp": 4 + (i % 4), "rain": 70 if 14 <= (h + i + 1) % 24 <= 18 else 20}
                                for i in range(12)]}
