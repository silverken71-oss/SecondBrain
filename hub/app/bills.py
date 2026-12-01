"""Factures et abonnements: échéances, montants, récurrence (mensuelle / annuelle)."""
from __future__ import annotations

import calendar
from datetime import date, timedelta
from typing import TYPE_CHECKING

from fastapi import HTTPException

from .kids import check_day
from .timeutil import to_iso

if TYPE_CHECKING:
    from .context import AppContext

RECURRENCES = ("monthly", "yearly")


def add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y, m = d.year + m // 12, m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def next_due(due: date, recurrence: str) -> date:
    return add_months(due, 1 if recurrence == "monthly" else 12)


def _view(row: dict, today: date) -> dict:
    due = row.get("due")
    return {"id": row["id"], "label": row["label"], "amount": row["amount"], "due": due,
            "recurrence": row["recurrence"], "paid": bool(row["paid"]), "source": row["source"],
            "days_left": (date.fromisoformat(due) - today).days if due else None}


def add_bill(ctx: AppContext, label: str, amount: float | None, due: str | None,
             recurrence: str | None, source: str = "manuel") -> dict:
    label = (label or "").strip()
    if not label:
        raise HTTPException(422, "Le nom de la facture est obligatoire.")
    if recurrence not in (None, *RECURRENCES):
        raise HTTPException(422, "Récurrence invalide : « monthly » ou « yearly » attendu.")
    if amount is not None and amount < 0:
        raise HTTPException(422, "Le montant ne peut pas être négatif.")
    if due:
        check_day(due)
    if recurrence and not due:
        raise HTTPException(422, "Une facture récurrente a besoin d'une échéance.")
    i = ctx.db.execute("INSERT INTO bills(label,amount,due,recurrence,paid,source) VALUES(?,?,?,?,0,?)",
                       (label[:120], amount, due or None, recurrence, source))
    return get_bill(ctx, i)


def get_bill(ctx: AppContext, bid: int) -> dict:
    rows = ctx.db.query("SELECT * FROM bills WHERE id=?", (bid,))
    if not rows:
        raise HTTPException(404, "Facture introuvable.")
    return _view(rows[0], ctx.clock().date())


def list_bills(ctx: AppContext, days: int = 60) -> list[dict]:
    """Unpaid bills due within `days` days (overdue and undated ones included), earliest first."""
    today = ctx.clock().date()
    limit = (today + timedelta(days=days)).isoformat()
    rows = ctx.db.query("SELECT * FROM bills WHERE paid=0 AND (due IS NULL OR due<=?) "
                        "ORDER BY due IS NULL, due, id", (limit,))
    return [_view(r, today) for r in rows]


def mark_paid(ctx: AppContext, bid: int) -> dict:
    """Mark paid; a recurring bill creates its next occurrence (same source, same amount)."""
    rows = ctx.db.query("SELECT * FROM bills WHERE id=?", (bid,))
    if not rows:
        raise HTTPException(404, "Facture introuvable.")
    row = rows[0]
    today = ctx.clock().date()
    nxt = None
    if not row["paid"]:
        ctx.db.execute("UPDATE bills SET paid=1, paid_on=? WHERE id=?", (to_iso(today), bid))
        if row["recurrence"] and row["due"]:
            nid = ctx.db.execute(
                "INSERT INTO bills(label,amount,due,recurrence,paid,source) VALUES(?,?,?,?,0,?)",
                (row["label"], row["amount"], next_due(date.fromisoformat(row["due"]), row["recurrence"]).isoformat(),
                 row["recurrence"], row["source"]))
            nxt = get_bill(ctx, nid)
    return {**get_bill(ctx, bid), "next": nxt}


def delete_bill(ctx: AppContext, bid: int) -> None:
    get_bill(ctx, bid)
    ctx.db.execute("DELETE FROM bills WHERE id=?", (bid,))
