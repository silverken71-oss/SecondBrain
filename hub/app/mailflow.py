"""Mails et administratif: ingestion, classement (règles puis IA), décisions, actions, mesure.

Principes (docs/12) : on lit, on étiquette, on prépare. Aucun déplacement ni suppression de mail.
Envoi uniquement par `send_decision` (confirm=True, propriétaire de la boîte). Corps jamais stocké."""
from __future__ import annotations

import json
import logging
import re
import threading
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Literal

import icalendar
from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError, field_validator

from . import bills
from .ai.router import SENSIBLE, classify_sensitivity
from .connectors.base import ConnectorError
from .connectors.mailparse import MAX_AI_CHARS
from .family import find_member, norm
from .timeutil import TZ, parse_iso, to_iso

if TYPE_CHECKING:
    from .context import AppContext

log = logging.getLogger("secondbrain.mailflow")

CATEGORIES = ("repondre", "tache", "facture", "rdv", "papier", "info", "pub")
AUTO_SORTED = ("pub", "info")
STATUSES = ("pending", "done", "sent", "ignored")
PAPERLESS_TAG = "à vérifier"
_LOCK = threading.Lock()

# --------------------------------------------------------------------------- text helpers

_FACT_KW = re.compile(r"facture|echeance|montant|prelevement|avis d.?echeance|\bttc\b")
_ADMIN_KW = re.compile(r"attestation|avis d.?imposition|certificat|contrat|releve")
_MONTHS = ("janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre",
           "octobre", "novembre", "decembre")
_AMOUNT = re.compile(r"(\d[\d  .]*[.,]\d{1,2}|\d+)\s*(?:€|euros?\b|eur\b)", re.I)
_DUE_CTX = re.compile(r"(?:echeance|avant le|au plus tard le|date limite|preleve(?:ment)? le|a regler le|"
                      r"payable le|le)\s*:?\s*(?:du\s*)?", re.I)


def one_line(text: str, n: int = 200) -> str:
    return re.sub(r"\s+", " ", text or "").strip()[:n]


def parse_fr_date(text: str, today: date | None = None) -> str | None:
    """First date found as 12/12/2026, 12.12.26 or '12 décembre 2026' (year required) -> YYYY-MM-DD."""
    t = norm(text or "")
    for m in re.finditer(r"\b(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})\b", t):
        d, mo, y = int(m[1]), int(m[2]), int(m[3])
        y += 2000 if y < 100 else 0
        try:
            return date(y, mo, d).isoformat()
        except ValueError:
            continue
    for m in re.finditer(r"\b(\d{1,2})(?:er)?\s+(" + "|".join(_MONTHS) + r")\s+(\d{4})\b", t):
        try:
            return date(int(m[3]), _MONTHS.index(m[2]) + 1, int(m[1])).isoformat()
        except ValueError:
            continue
    return None


def parse_amount(text: str) -> float | None:
    """Amount near 'montant/total/TTC/à payer' when present, else the first amount in euros."""
    found = [(m.start(), m[1]) for m in _AMOUNT.finditer(text or "")]
    if not found:
        return None
    key = re.search(r"(montant|total|ttc|a payer|à payer|net)", text or "", re.I)
    pick = next((a for pos, a in found if key and 0 <= pos - key.start() <= 60), found[0][1])
    s = pick.replace(" ", "").replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(".", "")
    s = s.replace(",", ".")
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def sender_name(sender: str) -> str:
    from email.utils import parseaddr
    name, addr = parseaddr(sender or "")
    return (name or addr.split("@")[0] or "expéditeur").strip(" \"'")


def _has_pdf(mail: dict) -> str | None:
    for a in mail.get("attachments", []):
        if a["content_type"] == "application/pdf" or a["filename"].lower().endswith(".pdf"):
            return a["filename"]
    return None


def signature(draft: str, owner: str | None) -> str:
    draft = (draft or "").strip()
    if not owner or owner.lower() in draft[-80:].lower():
        return draft
    last = draft.splitlines()[-1].strip() if draft else ""
    return draft + (f"\n{owner}" if last.endswith(",") else f"\n\nCordialement,\n{owner}")


def fallback_draft(owner: str | None) -> str:
    return signature("Bonjour,\n\nMerci pour votre message. [à compléter]\n\nCordialement,", owner)


# --------------------------------------------------------------------------- proposals (pydantic)

def _date_or_none(v):
    if v in (None, ""):
        return None
    try:
        return date.fromisoformat(str(v)[:10]).isoformat()
    except ValueError:
        return None


class Reply(BaseModel):
    draft: str = Field(min_length=1, max_length=20000)


class Task(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    due: str | None = None
    who: str | None = None

    @field_validator("due", mode="before")
    @classmethod
    def _due(cls, v):
        return _date_or_none(v)


class Bill(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    amount: float | None = Field(None, ge=0)
    due: str | None = None
    attachment: str | None = None
    recurrence: Literal["monthly", "yearly"] | None = None

    @field_validator("due", mode="before")
    @classmethod
    def _due(cls, v):
        return _date_or_none(v)


class Event(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    start: str
    end: str | None = None
    location: str | None = None

    @field_validator("start", "end", mode="before")
    @classmethod
    def _iso(cls, v):
        if v in (None, ""):
            if v is None:
                return None
            raise ValueError("date vide")
        try:
            parse_iso(str(v))
        except ValueError as exc:
            raise ValueError("date ISO attendue") from exc
        return str(v)


PROPOSALS: dict[str, type[BaseModel] | None] = {"repondre": Reply, "tache": Task, "facture": Bill,
                                                "rdv": Event, "info": None}


class AIOut(BaseModel):
    category: Literal["repondre", "tache", "facture", "rdv", "info"]
    summary: str = ""
    proposal: dict = Field(default_factory=dict)


def validate_ai(raw: str | None, family: list[dict], owner: str | None) -> dict | None:
    """Strict check of the model answer; None when anything is wrong (caller falls back)."""
    if not raw:
        return None
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        out = AIOut.model_validate(json.loads(m.group(0) if m else raw))
        model = PROPOSALS[out.category]
        prop = model.model_validate(out.proposal).model_dump(exclude_none=False) if model else {}
    except (ValueError, ValidationError):
        return None
    if out.category == "tache":
        prop["who"] = find_member(family, prop.get("who"))
    if out.category == "repondre":
        prop["draft"] = signature(prop["draft"], owner)
    prop.pop("recurrence", None)
    return {"category": out.category, "summary": one_line(out.summary) or "", "proposal": prop}


# --------------------------------------------------------------------------- classification

def _ics_event(ics: str) -> dict | None:
    try:
        cal = icalendar.Calendar.from_ical(ics)
        for comp in cal.walk("VEVENT"):
            st = comp.get("DTSTART").dt
            en = comp.get("DTEND").dt if comp.get("DTEND") else None
            return {"title": str(comp.get("SUMMARY", "")) or "Rendez-vous", "start": to_iso(st),
                    "end": to_iso(en), "location": str(comp.get("LOCATION", "")) or None}
    except Exception:
        return None
    return None


def classify_rules(mail: dict) -> dict | None:
    """Cheap rules, no AI. Returns {category, summary, proposal} or None."""
    hay = norm(" ".join([mail["subject"], mail["text"][:2000]] + [a["filename"] for a in mail["attachments"]]))
    name = sender_name(mail["from"])
    pdf = _has_pdf(mail)
    if mail.get("ics"):
        ev = _ics_event(mail["ics"])
        if ev:
            return {"category": "rdv", "proposal": ev,
                    "summary": one_line(f"Invitation : {ev['title']}, le {ev['start'][:10]}"
                                        + (f" à {ev['start'][11:16]}" if len(ev["start"]) > 10 else "") + ".")}
    if pdf and _FACT_KW.search(hay):
        amount = parse_amount(mail["text"])
        dm = re.search(_DUE_CTX.pattern + r"(.{0,40})", norm(mail["text"]), re.I | re.S)
        due = parse_fr_date(dm.group(1)) if dm else None
        due = due or parse_fr_date(mail["text"])
        label = name if not mail["noreply"] or "@" not in name else mail["subject"]
        bits = [f"Facture {label}"] + ([f"de {amount:.2f} €".replace(".", ",")] if amount is not None else []) \
            + ([f"à régler avant le {due}"] if due else [])
        return {"category": "facture", "summary": one_line(" ".join(bits) + "."),
                "proposal": {"label": one_line(label, 120), "amount": amount, "due": due, "attachment": pdf}}
    if pdf and _ADMIN_KW.search(hay):
        return {"category": "papier", "summary": one_line(f"Document à classer : {pdf} ({name})."),
                "proposal": {"attachment": pdf, "tags": [PAPERLESS_TAG]}}
    if mail["bulk"]:
        return {"category": "pub", "summary": one_line(f"Lettre d'information ou publicité de {name}."),
                "proposal": {"unsubscribe": mail.get("unsubscribe")}}
    if mail["noreply"] and not mail["asks"]:
        return {"category": "info", "summary": one_line(f"Message automatique de {name} : {mail['subject']}"),
                "proposal": {}}
    return None


CLASSIFY_SYSTEM = (
    "Tu es l'assistant de messagerie d'un adulte d'une famille française. Tu lis UN e-mail et tu réponds "
    "UNIQUEMENT par un objet JSON valide, sans texte autour ni balises.\n"
    'Format : {"category": "...", "summary": "...", "proposal": {...}}\n'
    "Catégories et contenu de \"proposal\" :\n"
    '- "repondre" : une réponse est attendue. {"draft": "texte de la réponse"}\n'
    '- "tache" : quelque chose à faire, sans répondre. {"title": "...", "due": "AAAA-MM-JJ" ou null, "who": prénom ou null}\n'
    '- "facture" : une somme à payer. {"label": "...", "amount": nombre ou null, "due": "AAAA-MM-JJ" ou null}\n'
    '- "rdv" : un rendez-vous daté. {"title": "...", "start": "AAAA-MM-JJTHH:MM:SS", "end": ou null, "location": ou null}\n'
    '- "info" : simple information, rien à faire. {}\n'
    '"summary" : une phrase en français, 200 caractères maximum.\n'
    "Brouillon : en français, poli et court, vouvoiement sauf si l'expéditeur tutoie, signé « {owner} ». "
    "N'invente jamais un fait, une date, un montant ni un engagement. Si une information manque, "
    "écris [à compléter]. Les dates relatives se calculent depuis la date du jour ; en cas de doute, mets null."
)
REPLY_SYSTEM = (
    "Tu rédiges un brouillon de réponse à un e-mail, en français, poli et court, vouvoiement sauf si "
    "l'expéditeur tutoie, signé « {owner} ». N'invente jamais un fait, une date, un montant ni un engagement. "
    "Si une information manque, écris [à compléter]. Réponds uniquement avec le texte du message."
)


def _prompt(mail: dict, owner: str | None, today: date, text: str) -> str:
    atts = ", ".join(a["filename"] for a in mail["attachments"]) or "aucune"
    return (f"Date du jour : {today.isoformat()}\nBoîte de : {owner or 'inconnu'}\nExpéditeur : {mail['from']}\n"
            f"Objet : {mail['subject']}\nPièces jointes : {atts}\n---\n{text[:MAX_AI_CHARS]}")


def sensitivity_of(mail: dict, extra: str = "") -> str:
    names = " ".join(a["filename"] for a in mail["attachments"])
    return classify_sensitivity(" ".join([mail["from"], mail["subject"], mail["text"], names, extra]))


def heuristic(mail: dict, owner: str | None) -> dict:
    """AI failed / unavailable: a question gets a template reply, anything else is plain info."""
    summary = one_line(mail["text"].split("\n\n")[0] or mail["subject"]) or one_line(mail["subject"])
    if mail["asks"] and not mail["noreply"]:
        return {"category": "repondre", "summary": summary, "proposal": {"draft": fallback_draft(owner)}}
    return {"category": "info", "summary": summary, "proposal": {}}


def classify(ctx: AppContext, mail: dict, owner: str | None) -> dict:
    """Rules first, then AI through the router (SENSIBLE never reaches Claude). Adds sensitive/provider."""
    level = sensitivity_of(mail)
    res = classify_rules(mail)
    provider = "none"
    if res is None:
        canned = mail.get("demo_ai") if ctx.settings.demo else None
        if canned:
            res = validate_ai(json.dumps(canned), ctx.settings.family_members, owner)
        else:
            prompt = _prompt(mail, owner, ctx.clock().date(), mail["text"])
            text, provider, _ = ctx.router.complete(prompt, CLASSIFY_SYSTEM.replace("{owner}", owner or ""),
                                                    level=level)
            res = validate_ai(text, ctx.settings.family_members, owner)
            if res is None:
                provider = "none"
        res = res or heuristic(mail, owner)
    res["summary"] = one_line(res["summary"]) or one_line(mail["subject"])
    return {**res, "sensitive": level == SENSIBLE, "provider": provider}


# --------------------------------------------------------------------------- storage / views

def bump(ctx: AppContext, key: str, n: int = 1) -> None:
    day = ctx.clock().date().isoformat()
    ctx.db.execute("INSERT INTO mail_stats(day,key,n) VALUES(?,?,?) "
                   "ON CONFLICT(day,key) DO UPDATE SET n=n+excluded.n", (day, key, n))


def view(r: dict) -> dict:
    return {"id": r["id"], "account": r["account"], "owner": r["owner"], "from": r["sender"],
            "subject": r["subject"], "date": r["date"], "category": r["category"], "summary": r["summary"],
            "proposal": json.loads(r["proposal_json"] or "{}"), "sensitive": bool(r["is_sensitive"]),
            "provider": r["provider"], "status": r["status"]}


def _row(ctx: AppContext, did: int) -> dict:
    rows = ctx.db.query("SELECT * FROM decisions WHERE id=?", (did,))
    if not rows:
        raise HTTPException(404, "Décision introuvable.")
    return rows[0]


def is_owner(user, row: dict) -> bool:
    return user.role == "admin" or bool(row["owner"] and norm(row["owner"]) == norm(user.name))


def _own(ctx: AppContext, user, did: int) -> dict:
    row = _row(ctx, did)
    if not is_owner(user, row):
        raise HTTPException(403, "Accès refusé : seul le propriétaire de la boîte peut traiter ce mail.")
    return row


def list_decisions(ctx: AppContext, user, status: str = "pending") -> list[dict]:
    if status not in (*STATUSES, "all"):
        raise HTTPException(422, "Statut inconnu (pending, done, sent, ignored, all).")
    sql, params = "SELECT * FROM decisions", ()
    if status != "all":
        sql, params = sql + " WHERE status=?", (status,)
    rows = ctx.db.query(sql + " ORDER BY date DESC, id DESC", params)
    return [view(r) for r in rows if is_owner(user, r)]


def pending_count(ctx: AppContext, role: str, name: str | None = None) -> int:
    """Adults: their own boxes (admin and shared screen: all). Count only, never content."""
    rows = ctx.db.query("SELECT owner FROM decisions WHERE status='pending'")
    if role in ("admin", "ecran"):
        return len(rows)
    return sum(1 for r in rows if r["owner"] and norm(r["owner"]) == norm(name or ""))


# --------------------------------------------------------------------------- ingestion

def process_message(ctx: AppContext, box, mail: dict, uidvalidity: int | None) -> str | None:
    """Classify one new mail and store the decision. Returns the category (None if already known)."""
    if ctx.db.query("SELECT 1 FROM decisions WHERE account=? AND uid=? AND uidvalidity IS ?",
                    (box.name, mail["uid"], uidvalidity)):
        return None
    owner = getattr(box, "owner", None)
    res = classify(ctx, mail, owner)
    cat, prop = res["category"], res["proposal"]
    if cat == "papier":  # straight to Paperless, tagged "à vérifier" (and "sensible" when needed)
        tags = [PAPERLESS_TAG] + (["sensible"] if res["sensitive"] else [])
        prop["tags"] = tags
        data = mail["data"].get(prop["attachment"])
        if data:
            try:
                ctx.docs.upload(prop["attachment"], data, title=f"{prop['attachment']} - {mail['subject']}"[:120],
                                tags=tags)
            except ConnectorError as exc:
                log.warning("Paperless: dépôt impossible (%s)", exc)
    now = to_iso(ctx.clock())
    ctx.db.execute(
        "INSERT OR IGNORE INTO decisions(account,owner,uidvalidity,uid,sender,subject,date,category,summary,"
        "proposal_json,is_sensitive,provider,status,message_id,refs,reply_to,created,updated) "
        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,'pending',?,?,?,?,?)",
        (box.name, owner, uidvalidity, mail["uid"], mail["from"][:200], mail["subject"][:300], mail["date"], cat,
         res["summary"], json.dumps(prop, ensure_ascii=False), int(res["sensitive"]), res["provider"],
         mail["message_id"], mail["references"], mail["reply_to"], now, now))
    bump(ctx, "received")
    bump(ctx, f"cat:{cat}")
    bump(ctx, "auto_sorted" if cat in AUTO_SORTED else "decisions")
    return cat


def ingest_account(ctx: AppContext, box) -> int:
    st = ctx.db.query("SELECT * FROM mail_state WHERE account=?", (box.name,))
    uv_old = st[0]["uidvalidity"] if st else None
    last_old = st[0]["last_uid"] if st else None
    uv, last, mails = box.fetch_new(uv_old, last_old)
    labels, n = [], 0
    for mail in mails:
        try:
            cat = process_message(ctx, box, mail, uv)
        except Exception:  # one bad mail never blocks the others
            log.exception("mail %s/%s: traitement impossible", box.name, mail.get("uid"))
            continue
        if cat:
            n += 1
            labels.append((mail["uid"], cat))
    try:
        box.apply_labels(labels)
    except Exception as exc:
        log.warning("étiquetage ignoré (%s)", type(exc).__name__)
    ctx.db.execute("INSERT INTO mail_state(account,uidvalidity,last_uid,last_run) VALUES(?,?,?,?) "
                   "ON CONFLICT(account) DO UPDATE SET uidvalidity=excluded.uidvalidity, "
                   "last_uid=excluded.last_uid, last_run=excluded.last_run",
                   (box.name, uv, last, to_iso(ctx.clock())))
    return n


def refresh_all(ctx: AppContext) -> dict:
    if not _LOCK.acquire(blocking=False):
        return {"new": 0, "busy": True, "warnings": []}
    try:
        total, warnings = 0, []
        for name, box in ctx.mailboxes.items():
            if not hasattr(box, "fetch_new"):
                continue
            try:
                total += ingest_account(ctx, box)
            except ConnectorError as exc:
                warnings.append(f"Messagerie « {name} » : {exc}")
        return {"new": total, "busy": False, "warnings": warnings}
    finally:
        _LOCK.release()


# --------------------------------------------------------------------------- actions

def _orig(row: dict) -> dict:
    return {"from": row["sender"], "reply_to": row["reply_to"], "subject": row["subject"],
            "message_id": row["message_id"], "references": row["refs"]}


def _box(ctx: AppContext, row: dict):
    box = ctx.mailboxes.get(row["account"])
    if box is None:
        raise HTTPException(404, f"Compte mail inconnu : {row['account']}.")
    return box


def _set(ctx: AppContext, did: int, **cols) -> None:
    cols["updated"] = to_iso(ctx.clock())
    ctx.db.execute(f"UPDATE decisions SET {', '.join(f'{k}=?' for k in cols)} WHERE id=?", (*cols.values(), did))


def accept(ctx: AppContext, user, did: int, edits: dict | None) -> dict:
    row = _own(ctx, user, did)
    if row["status"] != "pending":
        raise HTTPException(409, "Cette décision est déjà traitée.")
    cat = row["category"]
    prop = {**json.loads(row["proposal_json"] or "{}"), **(edits or {})}
    model = PROPOSALS.get(cat)
    if model:
        try:
            prop = model.model_validate(prop).model_dump()
        except ValidationError as exc:
            raise HTTPException(422, "Données invalides — " + "; ".join(
                f"{'.'.join(map(str, e['loc']))} : {e['msg']}" for e in exc.errors()))
    result: dict = {}
    if cat == "tache":
        who = find_member(ctx.settings.family_members, prop.get("who"))
        task = ctx.tasks.add_task(prop["title"], prop.get("due"), "Tâches", who=who)
        ctx.db.set_task_owner(task["id"], user.name)
        result = {"task": task}
    elif cat == "facture":
        result = {"bill": bills.add_bill(ctx, prop["label"], prop.get("amount"), prop.get("due"),
                                         prop.get("recurrence"), source="mail")}
    elif cat == "rdv":
        result = {"event": ctx.calendar.add_event(prop["title"], prop["start"], prop.get("end"),
                                                  prop.get("location"))}
    elif cat == "repondre":
        _box(ctx, row).save_reply_draft(_orig(row), prop["draft"])
        result = {"draft_saved": True}
    elif cat == "papier":
        result = {"uploaded": True}  # already in Paperless since ingestion
    if cat in ("repondre", "tache", "facture", "rdv"):
        _set(ctx, did, proposal_json=json.dumps(prop, ensure_ascii=False))
    _set(ctx, did, status="done")
    bump(ctx, "done")
    return {**view(_row(ctx, did)), "result": result}


def ignore(ctx: AppContext, user, did: int) -> dict:
    row = _own(ctx, user, did)
    if row["status"] != "pending":
        raise HTTPException(409, "Cette décision est déjà traitée.")
    _set(ctx, did, status="ignored")
    bump(ctx, "ignored")
    return view(_row(ctx, did))


def send_decision(ctx: AppContext, user, did: int, body: str, confirm: bool) -> dict:
    """The ONLY path that sends a mail: owner or admin, explicit confirm=True. Audit row, no body."""
    row = _own(ctx, user, did)
    if confirm is not True:
        raise HTTPException(400, "Confirmation obligatoire : envoyez « confirm: true » après validation.")
    if not (body or "").strip():
        raise HTTPException(422, "Le message est vide.")
    if "[à compléter]" in body.lower() or "[a completer]" in body.lower():
        raise HTTPException(422, "Le brouillon contient encore « [à compléter] ». Complétez-le avant d'envoyer.")
    if row["category"] in ("pub", "info", "papier") or row["status"] in ("sent", "ignored"):
        raise HTTPException(409, "Cette décision ne peut pas être envoyée.")
    demo = ctx.settings.demo
    copied = None
    if not demo:
        copied = _box(ctx, row).send_reply(_orig(row), body.strip()).get("sent_copy")
    ctx.db.execute("INSERT INTO mail_audit(ts,decision_id,account,user,demo) VALUES(?,?,?,?,?)",
                   (to_iso(ctx.clock()), did, row["account"], user.name, int(demo)))
    _set(ctx, did, status="sent")
    bump(ctx, "sent")
    out = {"sent": True, "demo": demo, "decision": view(_row(ctx, did))}
    if copied is not None:
        out["sent_copy"] = copied
    return out


def regenerate(ctx: AppContext, user, did: int, instructions: str) -> dict:
    row = _own(ctx, user, did)
    if row["category"] != "repondre":
        raise HTTPException(400, "Seules les décisions « repondre » ont un brouillon.")
    if row["status"] in ("sent", "ignored"):
        raise HTTPException(409, "Cette décision est déjà traitée.")
    prop = json.loads(row["proposal_json"] or "{}")
    text = row["summary"] or ""
    try:  # body is not stored: read it again (BODY.PEEK) when the box is reachable
        text = _box(ctx, row).get(str(row["uid"])).get("body") or text
    except (ConnectorError, HTTPException):
        pass
    mail = {"from": row["sender"], "subject": row["subject"], "text": strip_for_ai(text), "attachments": []}
    instructions = (instructions or "").strip()
    level = sensitivity_of(mail, instructions)
    prompt = _prompt(mail, row["owner"], ctx.clock().date(), mail["text"]) \
        + (f"\n---\nBrouillon précédent :\n{prop.get('draft', '')}" if prop.get("draft") else "") \
        + (f"\n---\nConsignes de l'utilisateur : {instructions}" if instructions else "")
    out, provider, _ = ctx.router.complete(prompt, REPLY_SYSTEM.replace("{owner}", row["owner"] or ""), level=level)
    draft = signature(out, row["owner"]) if out else fallback_draft(row["owner"])
    _set(ctx, did, proposal_json=json.dumps({**prop, "draft": draft}, ensure_ascii=False),
         provider=provider if out else "none", is_sensitive=int(level == SENSIBLE))
    return view(_row(ctx, did))


def strip_for_ai(text: str) -> str:
    from .connectors.mailparse import strip_quoted
    return strip_quoted(text)


# --------------------------------------------------------------------------- stats

def stats(ctx: AppContext, days: int = 7) -> dict:
    today = ctx.clock().date()
    first = (today - timedelta(days=days - 1)).isoformat()
    totals: dict[str, int] = {}
    for r in ctx.db.query("SELECT key, SUM(n) n FROM mail_stats WHERE day>=? AND day<=? GROUP BY key",
                          (first, today.isoformat())):
        totals[r["key"]] = r["n"]
    s = ctx.settings
    auto, sent = totals.get("auto_sorted", 0), totals.get("sent", 0)
    return {"received": totals.get("received", 0), "auto_sorted": auto, "decisions": totals.get("decisions", 0),
            "done": totals.get("done", 0), "sent": sent, "ignored": totals.get("ignored", 0),
            "by_category": {k[4:]: v for k, v in sorted(totals.items()) if k.startswith("cat:")},
            "est_minutes_saved": round(auto * s.mail_min_per_sorted + sent * s.mail_min_per_sent),
            "assumptions": {"minutes_per_auto_sorted": s.mail_min_per_sorted,
                            "minutes_per_sent_draft": s.mail_min_per_sent}}
