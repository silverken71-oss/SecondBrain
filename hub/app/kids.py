"""Quotidien enfant: garde (qui dépose / récupère), routines + étoiles, corvées en rotation,
mots entre parents, charge de la semaine. Données dans SQLite, dates en Europe/Paris (horloge du contexte)."""
from __future__ import annotations

import re
import json
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING

from fastapi import HTTPException

from .family import adults, children, find_member
from .timeutil import parse_iso, to_iso

if TYPE_CHECKING:
    from .context import AppContext

ICONS = ("dents", "habits", "chaussures", "petitdej", "toilettes", "mains", "cartable", "doudou",
         "bain", "pyjama", "histoire", "lit", "ranger", "manteau")
DEFAULT_COLOR = "#FFE45C"
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


# --------------------------------------------------------------------------- validation helpers

def member(ctx: AppContext, name: str | None, what: str = "membre") -> str | None:
    if name is None or not str(name).strip():
        return None
    found = find_member(ctx.settings.family_members, name)
    if found is None:
        raise HTTPException(422, f"« {str(name).strip()} » n'est pas un membre de la famille.")
    return found


def child_name(ctx: AppContext, name: str) -> str:
    found = member(ctx, name)
    if found is None or found not in [c["name"] for c in children(ctx.settings.family_members)]:
        raise HTTPException(422, f"« {name.strip()} » n'est pas un enfant de la famille.")
    return found


def check_time(value: str | None) -> str | None:
    if value in (None, ""):
        return None
    if not _TIME.match(value):
        raise HTTPException(422, f"Heure invalide « {value} » : format HH:MM attendu.")
    return value


def check_day(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise HTTPException(422, f"Date invalide « {value} » : format AAAA-MM-JJ attendu.")


# --------------------------------------------------------------------------- 1. garde

def set_pattern(ctx: AppContext, child: str, days: list[dict]) -> list[dict]:
    child = child_name(ctx, child)
    seen: set[int] = set()
    rows = []
    for d in days:
        wd = d["weekday"]
        if wd in seen:
            raise HTTPException(422, f"Jour de la semaine en double ({wd}).")
        seen.add(wd)
        row = (child, wd, member(ctx, d.get("drop_by")), member(ctx, d.get("pick_by")),
               (d.get("place") or "").strip() or None, check_time(d.get("drop_time")), check_time(d.get("pick_time")))
        if any(row[2:6]):
            rows.append(row)
    ctx.db.execute("DELETE FROM care_pattern WHERE child=?", (child,))
    for row in rows:
        ctx.db.execute("INSERT INTO care_pattern VALUES(?,?,?,?,?,?,?)", row)
    return ctx.db.query("SELECT * FROM care_pattern WHERE child=? ORDER BY weekday", (child,))


def get_pattern(ctx: AppContext) -> list[dict]:
    return ctx.db.query("SELECT * FROM care_pattern ORDER BY child, weekday")


def set_exception(ctx: AppContext, day: str, child: str, drop_by, pick_by, place, note) -> dict:
    check_day(day)
    child = child_name(ctx, child)
    vals = (member(ctx, drop_by), member(ctx, pick_by), (place or "").strip() or None, (note or "").strip() or None)
    ctx.db.execute("DELETE FROM care_exception WHERE day=? AND child=?", (day, child))
    ctx.db.execute("INSERT INTO care_exception(day,child,drop_by,pick_by,place,note) VALUES(?,?,?,?,?,?)",
                   (day, child, *vals))
    return ctx.db.query("SELECT * FROM care_exception WHERE day=? AND child=?", (day, child))[0]


def delete_exception(ctx: AppContext, day: str, child: str) -> None:
    child = child_name(ctx, child)
    if not ctx.db.query("SELECT id FROM care_exception WHERE day=? AND child=?", (day, child)):
        raise HTTPException(404, "Exception de garde introuvable.")
    ctx.db.execute("DELETE FROM care_exception WHERE day=? AND child=?", (day, child))


def childcare(ctx: AppContext, start: date, days: int) -> list[dict]:
    """One entry per child and per day with care; an exception overrides the weekly pattern field by field."""
    pattern = {(r["child"], r["weekday"]): r for r in ctx.db.query("SELECT * FROM care_pattern")}
    last = (start + timedelta(days=days - 1)).isoformat()
    exc = {(r["day"], r["child"]): r for r in ctx.db.query(
        "SELECT * FROM care_exception WHERE day>=? AND day<=?", (start.isoformat(), last))}
    out = []
    for i in range(days):
        d = start + timedelta(days=i)
        for ch in children(ctx.settings.family_members):
            p = pattern.get((ch["name"], d.weekday()))
            e = exc.get((d.isoformat(), ch["name"]))
            if not p and not e:
                continue
            merged = {k: (p or {}).get(k) for k in ("place", "drop_by", "pick_by", "drop_time", "pick_time")}
            for k in ("place", "drop_by", "pick_by"):
                if e and e.get(k):
                    merged[k] = e[k]
            if not any((merged["place"], merged["drop_by"], merged["pick_by"])):
                continue
            out.append({"date": d.isoformat(), "child": ch["name"], **merged,
                        "exception": e is not None, "note": e["note"] if e else None})
    return out


# --------------------------------------------------------------------------- 2. routines + étoiles

def _week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _stars(ctx: AppContext, child: str, today: date) -> tuple[int, int]:
    mon = _week_start(today)
    week = ctx.db.query("SELECT COUNT(*) n FROM routine_stars WHERE child=? AND day>=? AND day<=?",
                        (child, mon.isoformat(), (mon + timedelta(days=6)).isoformat()))[0]["n"]
    total = ctx.db.query("SELECT COUNT(*) n FROM routine_stars WHERE child=?", (child,))[0]["n"]
    return week, total


def child_routines(ctx: AppContext, child: dict, today: date) -> dict:
    day = today.isoformat()
    done = {(r["routine_id"], r["step_id"]) for r in ctx.db.query(
        "SELECT routine_id, step_id FROM routine_done WHERE day=?", (day,))}
    routines = []
    for r in ctx.db.query("SELECT * FROM routines WHERE child=? ORDER BY position, id", (child["name"],)):
        steps = [{"id": s["id"], "label": s["label"], "icon": s["icon"], "done": (r["id"], s["id"]) in done}
                 for s in r["steps"]]
        routines.append({"id": r["id"], "name": r["name"], "steps": steps,
                         "all_done": bool(steps) and all(s["done"] for s in steps)})
    week, total = _stars(ctx, child["name"], today)
    g = ctx.db.query("SELECT * FROM rewards WHERE child=?", (child["name"],))
    goal = None
    if g:
        progress = max(0, min(total - g[0]["base"], g[0]["target"]))
        goal = {"target": g[0]["target"], "label": g[0]["label"], "progress": progress,
                "reached": progress >= g[0]["target"]}
    return {"child": child["name"], "color": child["color"], "routines": routines,
            "stars_week": week, "stars_total": total, "goal": goal}


def routines_view(ctx: AppContext) -> list[dict]:
    today = ctx.clock().date()
    return [child_routines(ctx, c, today) for c in children(ctx.settings.family_members)]


def toggle_step(ctx: AppContext, rid: int, sid: int) -> dict:
    today = ctx.clock().date()
    day = today.isoformat()
    rows = ctx.db.query("SELECT * FROM routines WHERE id=?", (rid,))
    if not rows:
        raise HTTPException(404, "Routine introuvable.")
    r = rows[0]
    if sid not in [s["id"] for s in r["steps"]]:
        raise HTTPException(404, "Étape introuvable.")
    if ctx.db.query("SELECT 1 FROM routine_done WHERE routine_id=? AND step_id=? AND day=?", (rid, sid, day)):
        ctx.db.execute("DELETE FROM routine_done WHERE routine_id=? AND step_id=? AND day=?", (rid, sid, day))
    else:
        ctx.db.execute("INSERT INTO routine_done VALUES(?,?,?)", (rid, sid, day))
    n_done = ctx.db.query("SELECT COUNT(*) n FROM routine_done WHERE routine_id=? AND day=?", (rid, day))[0]["n"]
    awarded = False
    if r["steps"] and n_done >= len(r["steps"]) and not ctx.db.query(
            "SELECT 1 FROM routine_stars WHERE routine_id=? AND day=?", (rid, day)):
        ctx.db.execute("INSERT INTO routine_stars VALUES(?,?,?)", (rid, r["child"], day))  # once per routine per day
        awarded = True
    ch = next((c for c in ctx.settings.family_members if c["name"] == r["child"]),
              {"name": r["child"], "color": DEFAULT_COLOR})
    return {**child_routines(ctx, ch, today), "star_awarded": awarded}


def edit_routines(ctx: AppContext, items: list[dict]) -> list[dict]:
    """Full replace per child mentioned: routines absent from the list are deleted."""
    by_child: dict[str, list[dict]] = {}
    for it in items:
        by_child.setdefault(child_name(ctx, it["child"]), []).append(it)
    for child, its in by_child.items():
        keep = {it["id"] for it in its if it.get("id")}
        for old in ctx.db.query("SELECT id FROM routines WHERE child=?", (child,)):
            if old["id"] not in keep:
                ctx.db.execute("DELETE FROM routines WHERE id=?", (old["id"],))
                ctx.db.execute("DELETE FROM routine_done WHERE routine_id=?", (old["id"],))
        for pos, it in enumerate(its):
            steps, used = [], {s["id"] for s in it["steps"] if s.get("id")}
            nxt = max(used, default=0)
            for s in it["steps"]:
                sid = s.get("id")
                if not sid:
                    nxt += 1
                    sid = nxt
                steps.append({"id": sid, "label": s["label"].strip(), "icon": s["icon"]})
            blob = json.dumps(steps, ensure_ascii=False)
            if it.get("id"):
                if not ctx.db.query("SELECT 1 FROM routines WHERE id=? AND child=?", (it["id"], child)):
                    raise HTTPException(404, f"Routine {it['id']} introuvable pour {child}.")
                ctx.db.execute("UPDATE routines SET name=?, steps=?, position=? WHERE id=?",
                               (it["name"].strip(), blob, pos, it["id"]))
            else:
                ctx.db.execute("INSERT INTO routines(name,child,steps,position) VALUES(?,?,?,?)",
                               (it["name"].strip(), child, blob, pos))
    return routines_view(ctx)


def set_reward(ctx: AppContext, child: str, target: int | None, label: str | None) -> list[dict]:
    child = child_name(ctx, child)
    if not target:
        ctx.db.execute("DELETE FROM rewards WHERE child=?", (child,))
        return routines_view(ctx)
    label = (label or "").strip()
    if not label:
        raise HTTPException(422, "Le libellé de la récompense est obligatoire.")
    old = ctx.db.query("SELECT * FROM rewards WHERE child=?", (child,))
    base = old[0]["base"] if old and old[0]["target"] == target and old[0]["label"] == label \
        else _stars(ctx, child, ctx.clock().date())[1]
    ctx.db.execute("INSERT OR REPLACE INTO rewards VALUES(?,?,?,?)", (child, target, label, base))
    return routines_view(ctx)


# --------------------------------------------------------------------------- 3. corvées

def _next_due(every_days: int | None, weekdays: list[int], frm: date, inclusive: bool) -> date:
    if weekdays:
        d = frm if inclusive else frm + timedelta(days=1)
        while d.weekday() not in weekdays:
            d += timedelta(days=1)
        return d
    return frm if inclusive else frm + timedelta(days=every_days or 1)


def _chore_view(c: dict, today: date) -> dict:
    nd = date.fromisoformat(c["next_due"])
    who = c["rotation"][c["rotation_index"] % len(c["rotation"])] if c["rotation"] else None
    return {"id": c["id"], "title": c["title"], "who": who, "next_due": c["next_due"],
            "days_left": (nd - today).days}


def list_chores(ctx: AppContext, within_days: int | None = None) -> list[dict]:
    today = ctx.clock().date()
    out = [_chore_view(c, today) for c in ctx.db.query("SELECT * FROM chores ORDER BY next_due, id")]
    return [c for c in out if within_days is None or c["days_left"] <= within_days]


def add_chore(ctx: AppContext, title: str, every_days: int | None, weekdays: list[int] | None,
              rotation: list[str]) -> dict:
    if bool(every_days) == bool(weekdays):
        raise HTTPException(422, "Indiquez soit « every_days », soit « weekdays » (un seul des deux).")
    names = [member(ctx, n) for n in rotation]
    if not names or None in names:
        raise HTTPException(422, "La rotation doit contenir au moins un membre de la famille.")
    wds = sorted(set(weekdays or []))
    nd = _next_due(every_days, wds, ctx.clock().date(), True)
    i = ctx.db.execute("INSERT INTO chores(title,every_days,weekdays,rotation,next_due) VALUES(?,?,?,?,?)",
                       (title.strip(), every_days, json.dumps(wds), json.dumps(names, ensure_ascii=False),
                        nd.isoformat()))
    return _chore_view(ctx.db.query("SELECT * FROM chores WHERE id=?", (i,))[0], ctx.clock().date())


def chore_done(ctx: AppContext, cid: int) -> dict:
    rows = ctx.db.query("SELECT * FROM chores WHERE id=?", (cid,))
    if not rows:
        raise HTTPException(404, "Corvée introuvable.")
    c = rows[0]
    today = ctx.clock().date()
    nd = _next_due(c["every_days"], c["weekdays"], today, False)
    idx = (c["rotation_index"] + 1) % max(len(c["rotation"]), 1)
    ctx.db.execute("UPDATE chores SET rotation_index=?, next_due=?, last_done=? WHERE id=?",
                   (idx, nd.isoformat(), today.isoformat(), cid))
    return _chore_view(ctx.db.query("SELECT * FROM chores WHERE id=?", (cid,))[0], today)


def delete_chore(ctx: AppContext, cid: int) -> None:
    if not ctx.db.query("SELECT 1 FROM chores WHERE id=?", (cid,)):
        raise HTTPException(404, "Corvée introuvable.")
    ctx.db.execute("DELETE FROM chores WHERE id=?", (cid,))


# --------------------------------------------------------------------------- 4. mots entre parents

def _msg(r: dict) -> dict:
    return {**r, "pinned": bool(r["pinned"])}


def list_messages(ctx: AppContext, limit: int | None = None) -> list[dict]:
    now = ctx.clock()
    live = [_msg(r) for r in ctx.db.query("SELECT * FROM messages ORDER BY created DESC, id DESC")
            if r["pinned"] or not r["expires"] or parse_iso(r["expires"]) > now]
    return live[:limit] if limit else live


def add_message(ctx: AppContext, author: str, text: str, pinned: bool, days: int) -> dict:
    now = ctx.clock()
    m = find_member(ctx.settings.family_members, author)
    color = next((f["color"] for f in ctx.settings.family_members if f["name"] == m), DEFAULT_COLOR)
    i = ctx.db.execute("INSERT INTO messages(text,author,color,created,expires,pinned) VALUES(?,?,?,?,?,?)",
                       (text.strip(), m or author, color, to_iso(now), to_iso(now + timedelta(days=days)),
                        int(pinned)))
    return _msg(ctx.db.query("SELECT * FROM messages WHERE id=?", (i,))[0])


def delete_message(ctx: AppContext, mid: int) -> None:
    if not ctx.db.query("SELECT 1 FROM messages WHERE id=?", (mid,)):
        raise HTTPException(404, "Message introuvable.")
    ctx.db.execute("DELETE FROM messages WHERE id=?", (mid,))


# --------------------------------------------------------------------------- 5. charge de la semaine

def build_load(ctx: AppContext, tasks: list[dict], reminders: list[dict]) -> list[dict]:
    """Per adult: open tasks/reminders (late included) due within 7 days, chores due within 7 days,
    childcare drop/pick slots over the next 7 days."""
    today = ctx.clock().date()
    limit = today + timedelta(days=7)
    chores = list_chores(ctx, 7)
    slots = childcare(ctx, today, 7)
    out = []
    for a in adults(ctx.settings.family_members):
        n = a["name"]
        t = sum(1 for x in tasks + reminders
                if not x.get("done") and x.get("who") == n and x.get("due")
                and (d := parse_iso(x["due"])) is not None
                and (d.date() if isinstance(d, datetime) else d) <= limit)
        ch = sum(1 for c in chores if c["who"] == n)
        cc = sum((s["drop_by"] == n) + (s["pick_by"] == n) for s in slots)
        out.append({"name": n, "color": a["color"], "tasks": t, "chores": ch, "childcare": cc,
                    "total": t + ch + cc})
    return out


# --------------------------------------------------------------------------- demo data

def seed_demo_kids(ctx: AppContext) -> None:
    today = ctx.clock().date()
    fam = ctx.settings.family_members
    kids, grown = children(fam), adults(fam)
    if not kids or len(grown) < 2:
        return
    a, b, lea = grown[0]["name"], grown[1]["name"], kids[0]["name"]
    db = ctx.db
    if not db.query("SELECT 1 FROM care_pattern LIMIT 1"):
        days = [{"weekday": wd, "drop_by": a if wd % 2 == 0 else b, "pick_by": b if wd % 2 == 0 else a,
                 "place": "Crèche", "drop_time": "08:30", "pick_time": "17:30"} for wd in range(5)]
        set_pattern(ctx, lea, days)
        set_exception(ctx, (today + timedelta(days=1)).isoformat(), lea, None, b, None,
                      "Réunion tardive, Claire récupère")
    if not db.query("SELECT 1 FROM routines LIMIT 1"):
        def steps(*pairs):
            return [{"label": l, "icon": i} for i, l in pairs]
        edit_routines(ctx, [
            {"child": lea, "name": "Matin", "steps": steps(
                ("petitdej", "Petit-déjeuner"), ("dents", "Brosser les dents"), ("habits", "S'habiller"),
                ("chaussures", "Mettre les chaussures"), ("manteau", "Mettre le manteau"),
                ("doudou", "Prendre doudou"))},
            {"child": lea, "name": "Soir", "steps": steps(
                ("bain", "Bain"), ("pyjama", "Pyjama"), ("dents", "Brosser les dents"),
                ("histoire", "Histoire"), ("lit", "Au lit"))}])
        set_reward(ctx, lea, 10, "Sortie au parc")
    if not db.query("SELECT 1 FROM chores LIMIT 1"):
        for title, every, wds, rot in (("Lave-vaisselle", 1, None, [a, b]), ("Sortir les poubelles", None, [1], [a, b]),
                                       ("Linge", 3, None, [b, a]), ("Aspirateur", None, [5], [a, b]),
                                       ("Courses Drive", None, [4], [b, a])):
            c = add_chore(ctx, title, every, wds, rot)
            if title == "Linge":  # not due today
                db.execute("UPDATE chores SET next_due=? WHERE id=?", ((today + timedelta(days=1)).isoformat(), c["id"]))
    if not db.query("SELECT 1 FROM messages LIMIT 1"):
        add_message(ctx, a, "Rdv pédiatre jeudi 9 h, pense au carnet de santé", False, 3)
        add_message(ctx, b, "Il n'y a plus de couches taille 5 !", False, 3)
