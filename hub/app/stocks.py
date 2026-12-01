"""Stocks de la maison (couches, lait, pharmacie, ménager). Niveau bas/vide -> ajout aux courses (CalDAV « Courses»)."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from fastapi import HTTPException

from .connectors.base import ConnectorError
from .family import norm

if TYPE_CHECKING:
    from .context import AppContext

log = logging.getLogger("secondbrain.stocks")

CATEGORIES = ("Bébé", "Pharmacie", "Ménager", "Épicerie")
LEVELS = ("ok", "bas", "vide")


def _view(r: dict) -> dict:
    return {"id": r["id"], "name": r["name"], "category": r["category"], "level": r["level"],
            "auto_add": bool(r["auto_add"])}


def list_stocks(ctx: AppContext) -> list[dict]:
    rows = ctx.db.query("SELECT * FROM stocks ORDER BY CASE level WHEN 'vide' THEN 0 WHEN 'bas' THEN 1 ELSE 2 END, "
                        "category, name")
    return [_view(r) for r in rows]


def _get(ctx: AppContext, sid: int) -> dict:
    rows = ctx.db.query("SELECT * FROM stocks WHERE id=?", (sid,))
    if not rows:
        raise HTTPException(404, "Article de stock introuvable.")
    return rows[0]


def add_stock(ctx: AppContext, name: str, category: str, level: str = "ok", auto_add: bool = True) -> dict:
    name = name.strip()
    if not name:
        raise HTTPException(422, "Le nom est obligatoire.")
    if category not in CATEGORIES:
        raise HTTPException(422, "Catégorie inconnue (" + ", ".join(CATEGORIES) + ").")
    if level not in LEVELS:
        raise HTTPException(422, "Niveau inconnu (ok, bas, vide).")
    if any(norm(r["name"]) == norm(name) for r in ctx.db.query("SELECT name FROM stocks")):
        raise HTTPException(409, f"« {name} » est déjà dans les stocks.")
    i = ctx.db.execute("INSERT INTO stocks(name,category,level,auto_add) VALUES(?,?,?,?)",
                       (name, category, level, int(auto_add)))
    item = _view(_get(ctx, i))
    item["added_to_shopping"] = _maybe_add(ctx, item)
    return item


def open_shopping_titles(ctx: AppContext) -> set[str]:
    return {norm(t["title"]) for t in ctx.tasks.list_tasks("Courses") if not t["done"]}


def _maybe_add(ctx: AppContext, item: dict) -> bool:
    """Add the item to « Courses » when low/empty and auto_add, unless already on the open list."""
    if item["level"] == "ok" or not item["auto_add"]:
        return False
    try:
        if norm(item["name"]) in open_shopping_titles(ctx):
            return False
        ctx.tasks.add_task(item["name"], None, "Courses")
        return True
    except ConnectorError as exc:
        log.warning("stocks: ajout aux courses impossible (%s)", exc)
        return False


def set_level(ctx: AppContext, sid: int, level: str) -> dict:
    if level not in LEVELS:
        raise HTTPException(422, "Niveau inconnu (ok, bas, vide).")
    _get(ctx, sid)
    ctx.db.execute("UPDATE stocks SET level=? WHERE id=?", (level, sid))
    item = _view(_get(ctx, sid))
    item["added_to_shopping"] = _maybe_add(ctx, item)
    return item


def delete_stock(ctx: AppContext, sid: int) -> None:
    _get(ctx, sid)
    ctx.db.execute("DELETE FROM stocks WHERE id=?", (sid,))


def low_stocks(ctx: AppContext, shopping_titles: list[str]) -> list[dict]:
    """Articles bas/vides ; in_shopping = déjà sur la liste de courses ouverte."""
    on_list = {norm(t) for t in shopping_titles}
    return [{"id": s["id"], "name": s["name"], "category": s["category"], "level": s["level"],
             "in_shopping": norm(s["name"]) in on_list} for s in list_stocks(ctx) if s["level"] != "ok"]


def seed_demo_stocks(ctx: AppContext) -> None:
    if ctx.db.query("SELECT 1 FROM stocks LIMIT 1"):
        return
    for name, cat, level in (("Couches taille 5", "Bébé", "bas"), ("Lait de croissance", "Bébé", "ok"),
                             ("Doliprane enfant", "Pharmacie", "ok"), ("Liquide vaisselle", "Ménager", "ok"),
                             ("Café", "Épicerie", "ok")):
        ctx.db.execute("INSERT INTO stocks(name,category,level,auto_add) VALUES(?,?,?,1)", (name, cat, level))
