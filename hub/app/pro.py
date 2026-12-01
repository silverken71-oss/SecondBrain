"""Planning pro (plages de travail seulement, aucune donnée de patient) et conflits avec la garde."""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import TYPE_CHECKING

from fastapi import HTTPException

from . import kids
from .kids import check_day, check_time, member

if TYPE_CHECKING:
    from .context import AppContext

_HHMM = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def default_times(ctx: AppContext) -> tuple[str, str]:
    found = [m.group(0) for m in _HHMM.finditer(ctx.settings.childcare_default_times or "")]
    return (found[0] if found else "08:00", found[1] if len(found) > 1 else "18:00")


def get_pattern(ctx: AppContext) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for r in ctx.db.query("SELECT * FROM pro_pattern ORDER BY member, weekday, start_time"):
        out.setdefault(r["member"], []).append(
            {"weekday": r["weekday"], "start": r["start_time"], "end": r["end_time"], "label": r["label"]})
    return out


def set_pattern(ctx: AppContext, body: dict) -> dict[str, list[dict]]:
    """Replace the slots of every member present in `body`; other members are untouched."""
    rows = []
    for name, slots in (body or {}).items():
        who = member(ctx, name)
        if who is None or not isinstance(slots, list):
            raise HTTPException(422, f"Plages invalides pour « {name} ».")
        for s in slots:
            wd, st, en = s.get("weekday"), check_time(s.get("start")), check_time(s.get("end"))
            if not isinstance(wd, int) or not 0 <= wd <= 6 or not st or not en or st >= en:
                raise HTTPException(422, "Plage invalide : jour 0-6, début et fin HH:MM (début avant fin).")
            rows.append((who, wd, st, en, (s.get("label") or "").strip()[:60] or None))
    for who in {r[0] for r in rows} | {member(ctx, n) for n in (body or {})}:
        ctx.db.execute("DELETE FROM pro_pattern WHERE member=?", (who,))
    for r in rows:
        ctx.db.execute("INSERT INTO pro_pattern(member,weekday,start_time,end_time,label) VALUES(?,?,?,?,?)", r)
    return get_pattern(ctx)


def set_exception(ctx: AppContext, who: str, day: str, start: str | None, end: str | None,
                  label: str | None, off: bool) -> dict:
    name = member(ctx, who)
    if name is None:
        raise HTTPException(422, "Membre de la famille obligatoire.")
    check_day(day)
    st, en = check_time(start), check_time(end)
    if not off and (bool(st) != bool(en) or (st and en and st >= en)):
        raise HTTPException(422, "Indiquez un début et une fin (début avant fin), ou « off ».")
    ctx.db.execute("DELETE FROM pro_exception WHERE member=? AND day=?", (name, day))
    ctx.db.execute("INSERT INTO pro_exception(member,day,start_time,end_time,label,is_off) VALUES(?,?,?,?,?,?)",
                   (name, day, None if off else st, None if off else en, (label or "").strip()[:60] or None, int(off)))
    return _exc_view(ctx.db.query("SELECT * FROM pro_exception WHERE member=? AND day=?", (name, day))[0])


def delete_exception(ctx: AppContext, who: str, day: str) -> None:
    name = member(ctx, who)
    if name is None or not ctx.db.query("SELECT 1 FROM pro_exception WHERE member=? AND day=?", (name, day)):
        raise HTTPException(404, "Exception introuvable.")
    ctx.db.execute("DELETE FROM pro_exception WHERE member=? AND day=?", (name, day))


def _exc_view(r: dict) -> dict:
    return {"member": r["member"], "date": r["day"], "start": r["start_time"], "end": r["end_time"],
            "label": r["label"], "off": bool(r["is_off"])}


def list_exceptions(ctx: AppContext, who: str | None = None, days: int = 60) -> list[dict]:
    """Exceptions from today to today+days, by date."""
    today = ctx.clock().date()
    sql, params = "SELECT * FROM pro_exception WHERE day>=? AND day<=?", [today.isoformat(),
                                                                           (today + timedelta(days=days)).isoformat()]
    if who:
        name = member(ctx, who)
        sql, params = sql + " AND member=?", params + [name or who]
    return [_exc_view(r) for r in ctx.db.query(sql + " ORDER BY day, member", tuple(params))]


def slots_for(ctx: AppContext, name: str, day: date, pattern=None, exceptions=None) -> list[dict]:
    pattern = get_pattern(ctx) if pattern is None else pattern
    exc = (exceptions or {}).get((name, day.isoformat()))
    if exc is not None:
        if exc["is_off"]:
            return []
        if exc["start_time"] and exc["end_time"]:
            return [{"start": exc["start_time"], "end": exc["end_time"], "label": exc["label"]}]
    return [s for s in pattern.get(name, []) if s["weekday"] == day.weekday()]


def conflicts(ctx: AppContext, days: int = 14) -> list[dict]:
    """Childcare drop/pick times that fall inside a pro slot of the person in charge."""
    today = ctx.clock().date()
    pattern = get_pattern(ctx)
    if not pattern:
        return []
    exc = {(r["member"], r["day"]): r for r in ctx.db.query(
        "SELECT * FROM pro_exception WHERE day>=? AND day<=?",
        (today.isoformat(), (today + timedelta(days=days)).isoformat()))}
    d_drop, d_pick = default_times(ctx)
    out = []
    for c in kids.childcare(ctx, today, days):
        day = date.fromisoformat(c["date"])
        for kind, who, at in (("depose", c.get("drop_by"), c.get("drop_time") or d_drop),
                              ("recupere", c.get("pick_by"), c.get("pick_time") or d_pick)):
            if not who:
                continue
            for s in slots_for(ctx, who, day, pattern, exc):
                if s["start"] <= at < s["end"]:
                    verb = "Dépose" if kind == "depose" else "Récupération"
                    work = (s["label"] or "travail").lower()
                    out.append({"date": c["date"], "member": who, "kind": kind,
                                "detail": f"{verb} {c['child']} {at} · {work} {s['start']}-{s['end']}"})
                    break
    return sorted(out, key=lambda x: (x["date"], x["kind"] != "depose", x["member"]))
