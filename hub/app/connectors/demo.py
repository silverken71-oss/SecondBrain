"""In-memory demo connectors with realistic French family data."""
from __future__ import annotations

import itertools
import logging
from datetime import date, datetime, time, timedelta

from ..family import task_who
from ..timeutil import TZ, as_date, parse_iso, to_iso
from .base import ConnectorError

log = logging.getLogger("secondbrain.notify")


def _dt(d: date, h: int, m: int = 0) -> datetime:
    return datetime.combine(d, time(h, m), TZ)


class DemoTaskStore:
    LISTS = ("Tâches", "Courses", "Rappels")

    def __init__(self, today: date, family: list[dict] | None = None):
        self._family = family or []
        self._seq = itertools.count(1)
        self._tasks: list[dict] = []
        d = timedelta
        for t, due, cats in [
            ("Nettoyer la gouttière", today + d(days=5), ["Paul"]),
            ("Rendre les livres à la médiathèque", today, ["Claire"]),
            ("Prendre rendez-vous chez le dentiste", today + d(days=3), []),
            ("Inscrire Léa au judo", today + d(days=9), ["Claire"]),
            ("Trier les papiers du bureau", None, []),
        ]:
            self._add(t, to_iso(due), "Tâches", cats)
        for t in ["Lait", "Œufs", "Pain", "Pommes", "Lessive", "Yaourts nature"]:
            self._add(t, None, "Courses")
        self._add("Payer la taxe foncière", to_iso(today + d(days=20)), "Rappels", ["Paul"])
        self._add("Appeler le garage", to_iso(_dt(today + d(days=1), 9)), "Rappels", ["Claire"])
        self._add("Renouveler l'assurance habitation", to_iso(today + d(days=10)), "Rappels")
        for t, due, cats in [
            ("Payer la cantine", today - d(days=2), ["Claire"]),
            ("Réparer le vélo de Léa", today - d(days=1), ["Paul"]),
            ("Ranger sa chambre", today, ["Léa"]),
            ("Sortir les poubelles", today, ["Paul"]),
            ("Préparer le sac de piscine", today + d(days=1), ["Léa"]),
            ("Appeler le plombier", today + d(days=2), []),
            ("Signer le carnet de correspondance", today + d(days=4), ["Claire"]),
        ]:
            self._add(t, to_iso(due), "Tâches", cats)
        self._add("Chercher le colis au relais", to_iso(today + d(days=2)), "Rappels", ["Léa"])

    def _add(self, title, due, list_name, categories=None) -> dict:
        t = {"id": f"demo-{next(self._seq)}", "title": title, "due": due, "done": False,
             "list": list_name, "categories": list(categories or [])}
        self._tasks.append(t)
        return t

    def _public(self, t: dict) -> dict:
        d = dict(t)
        if t["list"] != "Courses":
            d["who"] = task_who(self._family, t["categories"], t["title"])
        return d

    def list_lists(self) -> list[str]:
        return list(self.LISTS)

    def list_tasks(self, list_name: str) -> list[dict]:
        return [self._public(t) for t in self._tasks if t["list"] == list_name]

    def add_task(self, title, due=None, list_name="Tâches", reminder=False, who=None) -> dict:
        if list_name not in self.LISTS:
            raise ConnectorError(f"Liste inconnue : {list_name}.")
        return self._public(self._add(title, due, list_name, [who] if who and list_name != "Courses" else []))

    def complete_task(self, task_id: str) -> dict:
        for t in self._tasks:
            if t["id"] == task_id:
                t["done"] = True
                return self._public(t)
        raise ConnectorError("Tâche introuvable.")


class DemoCalendar:
    def __init__(self, today: date):
        d = timedelta
        rows = [
            ("Réunion d'équipe MadeForMed", _dt(today, 10), _dt(today, 11), "Pro", "Visio"),
            ("Rendez-vous pédiatre (Léa)", _dt(today, 17, 15), _dt(today, 18), "Famille", "Cabinet Dr Martin"),
            ("Cours de natation", _dt(today + d(days=1), 18), _dt(today + d(days=1), 19), "Famille", "Piscine municipale"),
            ("Dîner chez les grands-parents", _dt(today + d(days=3), 19, 30), _dt(today + d(days=3), 22), "Famille", "Reims"),
            ("Conseil de classe", _dt(today + d(days=4), 17), _dt(today + d(days=4), 18), "Famille", "Collège"),
            ("Séminaire MadeForMed", _dt(today + d(days=6), 9), _dt(today + d(days=6), 17), "Pro", "Paris"),
        ]
        self._events = [
            {"id": f"ev-{i}", "title": t, "start": to_iso(s), "end": to_iso(e), "calendar": c, "location": loc}
            for i, (t, s, e, c, loc) in enumerate(rows, 1)
        ]

    def list_events(self, start, end) -> list[dict]:
        s, e = as_date(start), as_date(end)
        return [dict(ev) for ev in self._events if s <= as_date(ev["start"]) <= e]


class DemoDocuments:
    def __init__(self, today: date):
        self._today = today
        d = timedelta
        base = [
            ("Passeport (Paul)", ["identité", "sensible"], today - d(days=3000), today + d(days=45)),
            ("Avis d'imposition 2025", ["impôts", "sensible"], today - d(days=60), None),
            ("Facture EDF novembre", ["factures"], today - d(days=10), None),
            ("Contrat assurance habitation", ["assurance"], today - d(days=165), today + d(days=200)),
            ("Carnet de santé Léa", ["santé", "sensible"], today - d(days=900), None),
            ("Contrôle technique Clio", ["voiture"], today - d(days=300), today + d(days=420)),
        ]
        self._docs = [
            {"id": str(i), "title": t, "tags": tags, "created": to_iso(c),
             "url": f"https://paperless.demo.local/documents/{i}/details",
             "sensitive": "sensible" in tags, "expires": to_iso(exp)}
            for i, (t, tags, c, exp) in enumerate(base, 1)
        ]

    def _public(self, doc: dict, with_exp: bool = False) -> dict:
        out = {k: v for k, v in doc.items() if k != "expires"}
        if with_exp:
            out["expires"] = doc["expires"]
        return out

    def search(self, q: str) -> list[dict]:
        ql = q.lower()
        return [self._public(d) for d in self._docs
                if ql in d["title"].lower() or any(ql in t.lower() for t in d["tags"])]

    def recent(self, n: int = 20) -> list[dict]:
        return [self._public(d) for d in sorted(self._docs, key=lambda x: x["created"], reverse=True)[:n]]

    def expiring(self, days: int = 60) -> list[dict]:
        limit = self._today + timedelta(days=days)
        res = [self._public(d, True) for d in self._docs
               if d["expires"] and as_date(d["expires"]) <= limit]
        return sorted(res, key=lambda x: x["expires"])


class DemoMailBox:
    def __init__(self, name: str, today: date, mails: list[dict]):
        self.name = name
        self._mails = mails
        self.drafts: list[dict] = []
        self._today = today

    def list_actionable(self, n: int = 20) -> list[dict]:
        return [self._public(m) for m in self._mails][:n]

    @staticmethod
    def _public(m: dict) -> dict:
        return {k: v for k, v in m.items() if k not in ("body", "message_id")}

    def get(self, mail_id: str) -> dict:
        for m in self._mails:
            if m["id"] == mail_id:
                return dict(m)
        raise ConnectorError("Message introuvable.")

    def save_draft(self, mail_id: str, body: str) -> str:
        orig = self.get(mail_id)
        self.drafts.append({"in_reply_to": orig["message_id"], "subject": "Re: " + orig["subject"],
                            "body": body})
        return f"draft-{len(self.drafts)}"


def demo_mailboxes(today: date) -> dict[str, DemoMailBox]:
    def mk(i, acc, frm, subj, body, days_ago, needs):
        return {"id": str(i), "account": acc, "from": frm, "subject": subj,
                "date": to_iso(_dt(today - timedelta(days=days_ago), 9, 12)),
                "snippet": body[:90], "needs_reply": needs, "body": body,
                "message_id": f"<demo-{acc}-{i}@example.org>"}

    return {
        "univ": DemoMailBox("univ", today, [
            mk(1, "univ", "Secrétariat Master <secretariat@univ-reims.example>",
               "Réunion de rentrée : pouvez-vous confirmer votre présence ?",
               "Bonjour, pouvez-vous confirmer votre présence à la réunion du 12 ? Merci.", 1, True),
            mk(2, "univ", "Bibliothèque <bu@univ-reims.example>", "Rappel : retour d'ouvrages",
               "Vos ouvrages sont à rendre avant la fin du mois.", 3, False),
        ]),
        "gmail": DemoMailBox("gmail", today, [
            mk(1, "gmail", "Mamie <mamie@example.org>", "Dimanche midi ?",
               "Coucou, vous venez déjeuner dimanche ? Dis-moi combien vous serez.", 0, True),
            mk(2, "gmail", "Garage Dupont <contact@garage-dupont.example>", "Devis révision Clio",
               "Veuillez trouver ci-joint le devis. Merci de nous indiquer si vous le validez.", 2, True),
        ]),
        "hotmail": DemoMailBox("hotmail", today, [
            mk(1, "hotmail", "Mairie de Reims <noreply@mairie.example>", "Inscription cantine",
               "Les inscriptions à la cantine sont ouvertes jusqu'au 20.", 4, False),
            mk(2, "hotmail", "École Jules Ferry <ecole@example.org>", "Sortie scolaire : autorisation ?",
               "Pourriez-vous nous retourner l'autorisation signée pour la sortie au musée ?", 1, True),
        ]),
    }


class DemoNotifier:
    def __init__(self):
        self.sent: list[dict] = []

    def send(self, title: str, body: str, priority: str = "default") -> None:
        self.sent.append({"title": title, "body": body, "priority": priority})
        log.info("notification (démo) priority=%s title=%s", priority, title)


def seed_demo_db(db, today: date) -> None:
    """Populate house items, maintenance and one trip for the demo."""
    d = timedelta
    chaud = db.add_house_item("Chaudière gaz", "Cave", "Frisquet", to_iso(today - d(days=1800)),
                              to_iso(today + d(days=300)), "Contrat d'entretien annuel")
    db.add_house_item("Lave-linge", "Buanderie", "Bosch", to_iso(today - d(days=700)),
                      to_iso(today + d(days=30)), None)
    db.add_house_item("Réfrigérateur", "Cuisine", "Samsung", to_iso(today - d(days=2000)), None, None)
    db.add_maintenance("Entretien chaudière", 365, today, item_id=chaud["id"],
                       last_done=to_iso(today - d(days=340)))
    db.add_maintenance("Détartrage lave-linge", 90, today, last_done=to_iso(today - d(days=95)))
    db.add_maintenance("Nettoyage gouttières", 180, today, last_done=to_iso(today - d(days=60)))
    db.add_trip("Vacances à Lisbonne", to_iso(today + d(days=40)), to_iso(today + d(days=47)),
                "Lisbonne, Portugal",
                [{"type": "vol", "label": "Vol Paris-Lisbonne", "ref": "TP441"},
                 {"type": "hébergement", "label": "Appartement Alfama", "ref": "ABNB-8841"}])
