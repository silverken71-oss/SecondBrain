"""Demo data for mails/admin: decisions (through the real pipeline), bills, pro planning, 7 days of stats."""
from __future__ import annotations

from datetime import timedelta

from . import bills, mailflow, pro
from .family import adults, find_member
from .timeutil import to_iso


def seed_demo_mail(ctx) -> None:
    today = ctx.clock().date()
    db = ctx.db
    if not db.query("SELECT 1 FROM mail_stats LIMIT 1"):
        for i in range(1, 7):  # the 6 previous days
            day = (today - timedelta(days=i)).isoformat()
            recv, auto = 18 + 3 * (i % 3), 12 + 2 * (i % 3)
            for key, n in (("received", recv), ("auto_sorted", auto), ("decisions", recv - auto),
                           ("done", recv - auto - 1), ("sent", 1 + i % 3), ("ignored", i % 2),
                           ("cat:pub", auto - 5), ("cat:info", 5), ("cat:repondre", 3), ("cat:facture", 1),
                           ("cat:tache", 1), ("cat:rdv", recv - auto - 5)):
                db.execute("INSERT OR IGNORE INTO mail_stats(day,key,n) VALUES(?,?,?)", (day, key, max(n, 0)))
    if not db.query("SELECT 1 FROM bills LIMIT 1"):
        for label, amount, d, rec, src in (("Électricité", 84.20, 3, "monthly", "mail"),
                                           ("Assurance auto", 41.50, 12, "monthly", "manuel"),
                                           ("Assurance habitation", 312.00, 40, "yearly", "manuel")):
            bills.add_bill(ctx, label, amount, to_iso(today + timedelta(days=d)), rec, src)
    fam = ctx.settings.family_members
    paul = find_member(fam, "Paul") or (adults(fam)[0]["name"] if adults(fam) else None)
    if paul and not db.query("SELECT 1 FROM pro_pattern LIMIT 1"):
        slots = [{"weekday": wd, "start": "08:00", "end": "12:00" if wd == 2 else "19:00",
                  "label": "Consultations"} for wd in range(5)]
        pro.set_pattern(ctx, {paul: slots})
    mailflow.refresh_all(ctx)
