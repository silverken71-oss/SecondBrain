"""Table & Panier : lecture seule du menu du foyer (GET /api/menu, jeton Bearer). Cache 15 min."""
from __future__ import annotations

import logging
import time

import httpx

from .base import ConnectorError

log = logging.getLogger("secondbrain.tableetpanier")

CACHE_SECONDS = 15 * 60


def _title(meal) -> str | None:
    t = meal.get("title") if isinstance(meal, dict) else None
    return t.strip() if isinstance(t, str) and t.strip() else None


def _day_meals(block, days: list, offset: int) -> dict:
    """Meals of a day: prefers the "today"/"tomorrow" block, else the matching entry of days[]."""
    meals = block.get("meals") if isinstance(block, dict) else None
    if meals is None and isinstance(block, dict) and isinstance(block.get("index"), int):
        meals = next((d.get("meals") for d in days if d.get("index") == block["index"]), None)
    meals = meals if isinstance(meals, dict) else {}
    return {"d": _title(meals.get("d")), "s": _title(meals.get("s"))}


def dashboard_menu(data: dict, link: str) -> dict:
    """Titres seulement : {today:{d,s}, tomorrow:{d,s}, link}."""
    days = data.get("days") if isinstance(data.get("days"), list) else []
    return {"today": _day_meals(data.get("today"), days, 0), "tomorrow": _day_meals(data.get("tomorrow"), days, 1),
            "link": link}


class TablePanierMenu:
    def __init__(self, url: str, token: str, transport: httpx.BaseTransport | None = None, timer=time.monotonic):
        self.url = url.rstrip("/")
        self._client = httpx.Client(timeout=8, transport=transport, headers={"Authorization": f"Bearer {token}"})
        self._timer = timer
        self._cache: tuple[float, dict] | None = None

    def menu(self) -> dict:
        if self._cache is None or self._timer() - self._cache[0] > CACHE_SECONDS:
            try:
                r = self._client.get(f"{self.url}/api/menu")
                if r.status_code in (401, 403):
                    raise ConnectorError("Jeton Table & Panier invalide")
                r.raise_for_status()
                data = r.json()
                if not isinstance(data, dict):
                    raise ValueError("format")
            except ConnectorError:
                raise
            except (httpx.HTTPError, ValueError) as exc:
                log.warning("Table & Panier: %s", type(exc).__name__)
                raise ConnectorError("Table & Panier est injoignable.") from exc
            self._cache = (self._timer(), data)
        return dashboard_menu(self._cache[1], self.url)


class DemoMenu:
    url = "https://table-et-panier.example"

    def menu(self) -> dict:
        return {"today": {"d": "Gratin de courgettes et riz", "s": "Soupe de potiron, tartine de chèvre"},
                "tomorrow": {"d": "Poulet rôti, purée maison", "s": "Omelette aux herbes, salade"},
                "link": self.url}
