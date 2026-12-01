"""Business logic shared by API routes and the scheduler."""
from __future__ import annotations

import logging
from datetime import date, timedelta

from fastapi import HTTPException

from .ai.router import FALLBACK_REPLY, classify_sensitivity
from .commands.parser import ParsedCommand, parse_command
from .connectors.base import ConnectorError
from .family import event_who, extract_assignee
from .context import AppContext
from . import bills, kids, mailflow, pro, stocks
from .shopping import shopping_links
from .timeutil import as_date, to_iso

log = logging.getLogger("secondbrain.services")


class Collector:
    """Runs connector calls; a failure yields a default value and a French warning."""

    def __init__(self):
        self.warnings: list[str] = []

    def safe(self, label: str, fn, default):
        try:
            return fn()
        except ConnectorError as exc:
            self.warnings.append(f"{label} : {exc}")
        except Exception as exc:  # never let one connector break the dashboard
            log.exception("connector failure (%s)", label)
            self.warnings.append(f"{label} : erreur inattendue ({type(exc).__name__}).")
        return default


def _due_date(task: dict) -> date | None:
    return as_date(task.get("due")) if task.get("due") else None


def with_who(ctx: AppContext, events: list[dict]) -> list[dict]:
    """Add "who" (family member or None) to calendar events."""
    fam = ctx.settings.family_members
    return [{**e, "who": event_who(fam, e.get("calendar"), e.get("title", ""))} for e in events]


def shopping_items(ctx: AppContext) -> list[dict]:
    items = ctx.tasks.list_tasks("Courses")
    items.sort(key=lambda t: t["done"])
    return [{"id": t["id"], "title": t["title"], "done": t["done"], "links": shopping_links(t["title"])}
            for t in items]


def maintenance_due(ctx: AppContext, horizon_days: int = 30) -> list[dict]:
    today = ctx.clock().date()
    limit = today + timedelta(days=horizon_days)
    out = []
    for m in ctx.db.list_maintenance():
        nd = date.fromisoformat(m["next_due"])
        if nd <= limit:
            out.append({**m, "days_left": (nd - today).days})
    return out


def build_today(ctx: AppContext, role: str) -> dict:
    now = ctx.clock()
    today = now.date()
    c = Collector()
    adult = role not in ("enfant", "ecran")

    events = c.safe("Agenda", lambda: with_who(ctx, ctx.calendar.list_events(today, today)), [])
    for err in getattr(ctx.calendar, "last_errors", []):
        c.warnings.append(f"Agenda : {err}")
    tasks = c.safe("Tâches", lambda: ctx.tasks.list_tasks("Tâches"), [])
    tasks_due = [t for t in tasks if not t["done"] and _due_date(t) and _due_date(t) <= today]
    rem = c.safe("Rappels", lambda: ctx.tasks.list_tasks("Rappels"), [])
    horizon = today + timedelta(days=7)
    reminders = [t for t in rem if not t["done"] and _due_date(t) and _due_date(t) <= horizon]
    shop = c.safe("Courses", lambda: ctx.tasks.list_tasks("Courses"), [])
    shopping_count = sum(1 for t in shop if not t["done"])

    mails = 0
    expiring: list[dict] = []
    if adult:
        for name, box in ctx.mailboxes.items():
            got = c.safe(f"Messagerie « {name} »", lambda b=box: b.list_actionable(20), [])
            mails += sum(1 for m in got if m["needs_reply"])
        expiring = c.safe("Documents", lambda: ctx.docs.expiring(60), [])
    due = c.safe("Maison", lambda: maintenance_due(ctx), [])
    return {"date": today.isoformat(), "events": events, "tasks_due": tasks_due, "reminders": reminders,
            "shopping_count": shopping_count, "mails_actionable": mails, "expiring_docs": expiring,
            "maintenance_due": due, "warnings": c.warnings}


def build_dashboard(ctx: AppContext, role: str, user_name: str | None = None) -> dict:
    """Overview of everything to do, for the shared iMac screen (kiosk) and large screens.

    Shared screen ("ecran"): no mail content, no document links — only counts, titles and dates.
    Child: no mails, renewals or trips.
    """
    now = ctx.clock()
    today = now.date()
    week = today + timedelta(days=7)
    c = Collector()
    show_family_admin = role in ("ecran", "adulte", "admin")

    events = c.safe("Agenda", lambda: with_who(ctx, ctx.calendar.list_events(today, week - timedelta(days=1))), [])
    for err in getattr(ctx.calendar, "last_errors", []):
        c.warnings.append(f"Agenda : {err}")
    tasks = [t for t in c.safe("Tâches", lambda: ctx.tasks.list_tasks("Tâches"), []) if not t["done"]]
    late = [t for t in tasks if _due_date(t) and _due_date(t) < today]
    due_today = [t for t in tasks if _due_date(t) == today]
    this_week = [t for t in tasks if _due_date(t) and today < _due_date(t) < week]
    no_date = [t for t in tasks if not _due_date(t)]
    rem = c.safe("Rappels", lambda: ctx.tasks.list_tasks("Rappels"), [])
    reminders = sorted((t for t in rem if not t["done"] and _due_date(t) and _due_date(t) < week),
                       key=lambda t: t.get("due") or "")
    shop = [t["title"] for t in c.safe("Courses", lambda: ctx.tasks.list_tasks("Courses"), []) if not t["done"]]
    house = c.safe("Maison", lambda: maintenance_due(ctx, 30), [])
    weather = c.safe("Météo", lambda: ctx.weather.forecast(now), None) if ctx.weather else None
    menu = c.safe("Menu", ctx.menu.menu, None) if ctx.menu else None
    low = c.safe("Stocks", lambda: stocks.low_stocks(ctx, shop), [])

    mails = 0
    renewals: list[dict] = []
    trips: list[dict] = []
    if show_family_admin:
        for name, box in ctx.mailboxes.items():
            got = c.safe(f"Messagerie « {name} »", lambda b=box: b.list_actionable(20), [])
            mails += sum(1 for m in got if m["needs_reply"])
        docs = c.safe("Documents", lambda: ctx.docs.expiring(60), [])
        renewals = [{"title": d["title"], "expires": d.get("expires")} for d in docs]  # no url, no tags
        trips = [{"title": t["title"], "start": t["start"], "end": t.get("end"), "destination": t.get("destination")}
                 for t in ctx.db.list_trips() if (as_date(t.get("end") or t["start"]) or today) >= today][:3]
    open_rem = [t for t in rem if not t["done"]]
    due_bills = [b for b in bills.list_bills(ctx, 14) if b["due"]]  # unpaid, due within 14 days, amounts shown
    decisions = mailflow.pending_count(ctx, role, user_name) if show_family_admin else 0  # count only, never content
    return {"date": today.isoformat(), "now": to_iso(now), "events": events,
            "bills": due_bills, "conflicts": pro.conflicts(ctx, 7), "decisions_count": decisions,
            "tasks": {"late": late, "today": due_today, "week": this_week, "no_date": no_date[:8]},
            "reminders": reminders, "shopping": shop, "maintenance": house, "renewals": renewals,
            "trips": trips, "mails_actionable": mails, "family": ctx.settings.family_members,
            "childcare": kids.childcare(ctx, today, 2), "routines": kids.routines_view(ctx),
            "chores": kids.list_chores(ctx, 2), "messages": kids.list_messages(ctx, 3),
            "load": kids.build_load(ctx, tasks, open_rem), "weather": weather, "menu": menu,
            "stocks_low": low, "warnings": c.warnings}


def build_sync(ctx: AppContext, role: str) -> dict:
    now = ctx.clock()
    today = now.date()
    c = Collector()
    adult = role not in ("enfant", "ecran")
    data = {
        "generated_at": to_iso(now),
        "today": build_today(ctx, role),
        "tasks": {name: c.safe(name, lambda n=name: ctx.tasks.list_tasks(n), [])
                  for name in ("Tâches", "Rappels")},
        "shopping": c.safe("Courses", lambda: shopping_items(ctx), []),
        "calendar": c.safe("Agenda", lambda: with_who(ctx, ctx.calendar.list_events(today, today + timedelta(days=14))), []),
        "house_items": ctx.db.list_house_items(),
        "family": ctx.settings.family_members,
        "stocks": stocks.list_stocks(ctx),
    }
    if adult:
        data["maintenance"] = ctx.db.list_maintenance()
        data["trips"] = ctx.db.list_trips()
        data["documents"] = c.safe("Documents", lambda: ctx.docs.recent(20), [])
        mails: list[dict] = []
        for name, box in ctx.mailboxes.items():
            mails += c.safe(f"Messagerie « {name} »", lambda b=box: b.list_actionable(20), [])
        data["mails"] = mails
    data["warnings"] = c.warnings + data["today"]["warnings"]
    return data


# --------------------------------------------------------------------------- mail drafts

DRAFT_SYSTEM = ("Tu rédiges des brouillons de réponse à des e-mails, en français, ton poli et concis. "
                "Tu ne promets rien de définitif. Réponds uniquement avec le texte du message.")


def make_draft(ctx: AppContext, account: str, mail_id: str, instructions: str | None) -> dict:
    """Generate a reply and SAVE it as a draft. Nothing is ever sent."""
    box = ctx.mailboxes.get(account)
    if box is None:
        raise HTTPException(404, f"Compte mail inconnu : {account}.")
    mail = box.get(mail_id)
    instructions = (instructions or "").strip()
    prompt = (f"Rédige une réponse au message suivant.\nExpéditeur : {mail.get('from')}\n"
              f"Objet : {mail.get('subject')}\n\n{mail.get('body', mail.get('snippet', ''))}\n\n"
              + (f"Consignes de l'utilisateur : {instructions}\n" if instructions else ""))
    level = classify_sensitivity(prompt)
    text, provider, _ = ctx.router.complete(prompt, DRAFT_SYSTEM, level=level)
    draft = text or FALLBACK_REPLY
    box.save_draft(mail_id, draft)
    return {"draft": draft, "provider": provider if text else "none", "saved": True}


# --------------------------------------------------------------------------- commands

CHILD_INTENTS = {"courses.ajouter", "tache.creer", "inconnu"}
REWRITE_SYSTEM = ("Reformule la consigne de l'utilisateur en UNE phrase au format exact : "
                  "« Ajoute X, Y aux courses » ou « Rappelle-moi le JJ/MM à HHh de ... » ou "
                  "« Tâche : ... » ou « Note : ... ». Si impossible, réponds INCONNU.")


def _parse_with_ai_fallback(ctx: AppContext, text: str, now) -> ParsedCommand:
    parsed = parse_command(text, now)
    if parsed.intent != "inconnu":
        return parsed
    try:
        out, _prov, _lvl = ctx.router.complete(text, REWRITE_SYSTEM)
    except Exception:
        return parsed
    if out and "INCONNU" not in out.upper():
        again = parse_command(out.strip().splitlines()[0], now)
        if again.intent != "inconnu":
            return again
    return parsed


TASK_INTENTS = ("tache.creer", "rappel.creer")


def _assign(ctx: AppContext, parsed: ParsedCommand, text: str, now) -> ParsedCommand:
    """Detect "pour Nom", "Nom doit ...", "Nom : ...", "à Nom de ..." (family members only)."""
    fam = ctx.settings.family_members
    if parsed.intent == "inconnu":
        who, rest = extract_assignee(text, fam)
        if not who:
            return parsed
        again = parse_command("Tâche : " + rest, now)
        if again.intent != "tache.creer":
            return parsed
        again.params["who"] = who
        again.preview += f" (pour {who})"
        return again
    if parsed.intent in TASK_INTENTS:
        old = parsed.params["title"]
        who, title = extract_assignee(old, fam)
        if who:
            parsed.params = {**parsed.params, "title": title, "who": who}
            parsed.preview = parsed.preview.replace(old, title, 1) + f" (pour {who})"
    return parsed


def run_command(ctx: AppContext, user, text: str, dry_run: bool) -> dict:
    now = ctx.clock()
    parsed = _assign(ctx, parse_command(text, now), text, now)
    if parsed.intent == "inconnu":
        parsed = _assign(ctx, _parse_with_ai_fallback(ctx, text, now), text, now)
    intent = parsed.intent
    # Shopping runs directly (contract exception); everything else needs dry_run=False.
    execute = intent != "inconnu" and (intent == "courses.ajouter" or not dry_run)
    if execute and user.is_child and intent not in CHILD_INTENTS:
        raise HTTPException(403, "Accès refusé : les comptes enfants peuvent seulement ajouter des "
                                 "courses et créer leurs propres tâches.")
    out = {"intent": intent, "params": parsed.params, "preview": parsed.preview, "executed": False}
    if execute:
        out["result"] = _execute(ctx, user, parsed)
        out["executed"] = True
    ctx.db.log_command(to_iso(now), user.name, intent, out["executed"])
    return out


def _execute(ctx: AppContext, user, p: ParsedCommand) -> dict:
    prm = p.params
    if p.intent == "courses.ajouter":
        return {"added": [ctx.tasks.add_task(i, None, "Courses") for i in prm["items"]]}
    if p.intent == "rappel.creer":
        return {"task": ctx.tasks.add_task(prm["title"], prm["due"], "Rappels", reminder=True,
                                          who=prm.get("who"))}
    if p.intent == "tache.creer":
        t = ctx.tasks.add_task(prm["title"], prm["due"], "Tâches", who=prm.get("who"))
        ctx.db.set_task_owner(t["id"], user.name)
        return {"task": t}
    if p.intent == "note.creer":
        return {"note": ctx.db.add_note(prm["text"], prm["sensitive"], to_iso(ctx.clock()), user.name)}
    raise HTTPException(400, "Consigne non exécutable.")


# --------------------------------------------------------------------------- trips

def trip_checklist(trip: dict) -> list[dict]:
    dest = trip.get("destination") or "la destination"
    groups = {
        "papiers": ["Passeports / cartes d'identité en cours de validité", "Billets et réservations (copie hors ligne)",
                    "Assurance voyage et carte européenne d'assurance maladie", "Permis de conduire",
                    f"Vérifier les formalités d'entrée pour {dest}"],
        "santé": ["Ordonnances et médicaments", "Trousse de pharmacie", "Carnets de santé des enfants"],
        "maison": ["Vider les poubelles et le réfrigérateur", "Fermer volets et fenêtres",
                   "Prévenir un voisin et faire relever le courrier", "Régler le chauffage / thermostat",
                   "Couper l'eau si absence longue"],
        "valise": ["Vêtements adaptés à la météo", "Chargeurs, batteries externes et adaptateur",
                   "Trousse de toilette", "Doudous et jeux pour les enfants"],
    }
    return [{"category": cat, "label": label, "done": False} for cat, labels in groups.items() for label in labels]
