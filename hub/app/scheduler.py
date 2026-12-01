"""Background jobs: 07:00 digest and daily expiry/maintenance checks (asyncio loop)."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from .context import AppContext
from .services import Collector, build_today
from .timeutil import as_date, to_iso

log = logging.getLogger("secondbrain.scheduler")

DOC_THRESHOLDS = (7, 30, 60)  # days before expiry


def _digest_body(today: dict) -> str:
    lines = [f"{len(today['events'])} événement(s), {len(today['tasks_due'])} tâche(s) à faire, "
             f"{len(today['reminders'])} rappel(s), {today['shopping_count']} article(s) de courses."]
    if today["mails_actionable"]:
        lines.append(f"{today['mails_actionable']} mail(s) à traiter.")
    for ev in today["events"][:5]:
        lines.append(f"- {ev['start'][11:16] or 'journée'} {ev['title']}")
    return "\n".join(lines)


def send_digest(ctx: AppContext) -> dict:
    today = build_today(ctx, "admin")
    ctx.notifier.send(f"Aujourd'hui, {today['date']}", _digest_body(today))
    return today


def run_checks(ctx: AppContext) -> dict:
    """Document expiry (60/30/7 days) and due house maintenance; each alert fires once."""
    now = ctx.clock()
    today = now.date()
    c = Collector()
    sent: list[str] = []

    docs = c.safe("Documents", lambda: ctx.docs.expiring(max(DOC_THRESHOLDS)), [])
    for d in docs:
        days = (as_date(d["expires"]) - today).days
        thr = next((t for t in DOC_THRESHOLDS if days <= t), None)
        if thr is None:
            continue
        key = f"doc:{d['id']}:{thr}"
        if ctx.db.alert_sent(key):
            continue
        prio = "high" if thr <= 30 else "default"
        ctx.notifier.send("Document bientôt expiré", f"« {d['title']} » expire dans {max(days, 0)} jour(s).", prio)
        if not ctx.db.alert_sent(f"doctask:{d['id']}"):
            c.safe("Rappels", lambda d=d: ctx.tasks.add_task(f"Renouveler : {d['title']}", d["expires"],
                                                           "Rappels", reminder=True), None)
            ctx.db.mark_alert(f"doctask:{d['id']}", to_iso(now))
        ctx.db.mark_alert(key, to_iso(now))
        sent.append(key)

    for m in ctx.db.list_maintenance():
        if as_date(m["next_due"]) > today:
            continue
        key = f"maint:{m['id']}:{m['next_due']}"
        if ctx.db.alert_sent(key):
            continue
        ctx.notifier.send("Entretien à faire", f"{m['title']} (prévu le {m['next_due']}).", "default")
        c.safe("Rappels", lambda m=m: ctx.tasks.add_task(m["title"], m["next_due"], "Rappels", reminder=True), None)
        ctx.db.mark_alert(key, to_iso(now))
        sent.append(key)
    return {"alerts": sent, "warnings": c.warnings}


def run_daily(ctx: AppContext) -> dict:
    return {"digest": send_digest(ctx)["date"], **run_checks(ctx)}


def seconds_until_next(ctx: AppContext, hour: int = 7) -> float:
    now = ctx.clock()
    nxt = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    if nxt <= now:
        nxt += timedelta(days=1)
    return (nxt - now).total_seconds()


async def scheduler_loop(ctx: AppContext) -> None:
    while True:
        await asyncio.sleep(seconds_until_next(ctx))
        try:
            await asyncio.to_thread(run_daily, ctx)
        except Exception:
            log.exception("daily job failed")
        await asyncio.sleep(61)  # avoid double firing within the same minute


async def mail_loop(ctx: AppContext) -> None:
    """Ingest new mails every SB_MAIL_POLL_MIN minutes (first run right away)."""
    from . import mailflow
    while True:
        try:
            await asyncio.to_thread(mailflow.refresh_all, ctx)
        except Exception:
            log.exception("mail ingestion failed")
        await asyncio.sleep(max(1, ctx.settings.mail_poll_min) * 60)
