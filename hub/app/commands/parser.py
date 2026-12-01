"""Rule-based French command parser (architecture section 3.3). Free and offline.

`parse_command(text, now)` is pure: `now` is injectable for tests (Europe/Paris).
Matching runs on an accent-stripped, lowercase copy of the text that has the SAME
length as the original, so spans found on it can slice the original wording.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from ..ai.router import SENSIBLE, classify_sensitivity
from ..timeutil import TZ, to_iso

WEEKDAYS = {"lundi": 0, "mardi": 1, "mercredi": 2, "jeudi": 3, "vendredi": 4, "samedi": 5, "dimanche": 6}
WEEKDAY_FR = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MONTHS = {"janvier": 1, "fevrier": 2, "mars": 3, "avril": 4, "mai": 5, "juin": 6, "juillet": 7,
          "aout": 8, "septembre": 9, "octobre": 10, "novembre": 11, "decembre": 12}
MONTH_FR = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
            "octobre", "novembre", "décembre"]
NUMWORDS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7,
            "huit": 8, "neuf": 9, "dix": 10}

INTENTS = ("courses.ajouter", "rappel.creer", "tache.creer", "note.creer", "inconnu")


@dataclass
class ParsedCommand:
    intent: str
    params: dict = field(default_factory=dict)
    preview: str = ""


def normalize(text: str) -> str:
    """Lowercase, strip accents, unify apostrophes; output length == input length."""
    out = []
    for ch in text:
        if ch in "’`´":
            out.append("'")
        elif ch in "œŒ":
            out.append("o")
        elif ch in "æÆ":
            out.append("a")
        else:
            base = unicodedata.normalize("NFD", ch)[0]
            out.append(base.lower() if len(base.lower()) == 1 else ch)
    return "".join(out)


def fr_date(d: date) -> str:
    return f"{WEEKDAY_FR[d.weekday()]} {d.day} {MONTH_FR[d.month - 1]} {d.year}"


# --------------------------------------------------------------------------- dates

_TIME = re.compile(r"(?<![\d/])(?:\b(?:a|vers)\s+)?\b(\d{1,2})\s?(?:h|:)\s?([0-5]\d)?(?![\d/])")
_MIDI = re.compile(r"\b(?:a\s+)?(midi)\b")
_APRES_DEMAIN = re.compile(r"\bapres[- ]demain\b")
_DEMAIN = re.compile(r"(?<!apres-)(?<!apres )\bdemain\b")
_AUJ = re.compile(r"\baujourd'?\s?hui\b")
_DANS = re.compile(r"\bdans\s+(\d+|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix)\s+"
                   r"(jours?|semaines?|mois)\b")
_MONTH_DATE = re.compile(r"\b(?:le\s+)?(\d{1,2})(?:er)?\s+(" + "|".join(MONTHS) + r")(?:\s+(\d{4}))?\b")
_NUM_DATE = re.compile(r"\b(?:le\s+)?(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b")
_WEEKDAY = re.compile(r"\b(?:(?:ce|le)\s+)?(" + "|".join(WEEKDAYS) + r")(?:\s+(?:prochain|suivant))?\b")
_NEXT_WEEK = re.compile(r"\b(?:la\s+)?semaine\s+prochaine\b")
_PREFIX = re.compile(r"(?:\b(?:pour|avant|vers|d'ici|a|le|ce)\s+)+$")


def _num(token: str) -> int:
    return int(token) if token.isdigit() else NUMWORDS[token]


def _safe_date(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def extract_when(text: str, now: datetime) -> tuple[date | None, time | None, str]:
    """Find a date and/or time in `text`. Returns (date, time, text-with-those-parts-removed)."""
    norm = normalize(text)
    today = now.date()
    spans: list[tuple[int, int]] = []
    found: date | None = None
    when_time: time | None = None

    def take(m: re.Match, widen: bool = True) -> None:
        s, e = m.start(), m.end()
        if widen:
            p = _PREFIX.search(norm[:s])
            if p:
                s = p.start()
        spans.append((s, e))

    # --- date (first successful rule wins)
    if (m := _APRES_DEMAIN.search(norm)):
        found = today + timedelta(days=2); take(m)
    elif (m := _DEMAIN.search(norm)):
        found = today + timedelta(days=1); take(m)
    elif (m := _AUJ.search(norm)):
        found = today; take(m)
    elif (m := _DANS.search(norm)):
        n, unit = _num(m.group(1)), m.group(2)
        if unit.startswith("jour"):
            found = today + timedelta(days=n)
        elif unit.startswith("semaine"):
            found = today + timedelta(weeks=n)
        else:
            from dateutil.relativedelta import relativedelta
            found = today + relativedelta(months=n)
        take(m, widen=False)
    elif (m := _MONTH_DATE.search(norm)) and _resolve_dm(int(m.group(1)), MONTHS[m.group(2)], m.group(3), today):
        found = _resolve_dm(int(m.group(1)), MONTHS[m.group(2)], m.group(3), today); take(m)
    elif (m := _NUM_DATE.search(norm)) and _resolve_dm(int(m.group(1)), int(m.group(2)), m.group(3), today):
        found = _resolve_dm(int(m.group(1)), int(m.group(2)), m.group(3), today); take(m)
    elif (m := _WEEKDAY.search(norm)):
        delta = (WEEKDAYS[m.group(1)] - today.weekday()) % 7 or 7
        found = today + timedelta(days=delta); take(m)
    elif (m := _NEXT_WEEK.search(norm)):
        found = today + timedelta(days=7); take(m)

    # --- time
    tm = _TIME.search(norm)
    if tm and int(tm.group(1)) < 24:
        when_time = time(int(tm.group(1)), int(tm.group(2) or 0))
        s = tm.start()
        if not any(s < b and a < tm.end() for a, b in spans):
            spans.append((s, tm.end()))
    elif (mm := _MIDI.search(norm)):
        when_time = time(12, 0)
        spans.append((mm.start(), mm.end()))

    if found is None and when_time is not None:
        found = today if when_time > now.time().replace(tzinfo=None) else today + timedelta(days=1)

    # remove spans from the original text (right to left, merging overlaps)
    cleaned = text
    for s, e in sorted(spans, reverse=True):
        cleaned = cleaned[:s] + " " + cleaned[e:]
    return found, when_time, re.sub(r"\s+", " ", cleaned).strip()


def _resolve_dm(day: int, month: int, year: str | None, today: date) -> date | None:
    if year:
        y = int(year)
        y = y + 2000 if y < 100 else y
        return _safe_date(y, month, day)
    d = _safe_date(today.year, month, day)
    if d is None:
        return None
    return d if d >= today else _safe_date(today.year + 1, month, day)


def _due_iso(d: date | None, t: time | None) -> str | None:
    if d is None:
        return None
    return to_iso(datetime.combine(d, t, TZ)) if t else d.isoformat()


# --------------------------------------------------------------------------- intents

_POLITE = r"(?:(?:peux-tu|peux tu|tu peux|pouvez-vous|vous pouvez|s'il te plait|s'il vous plait|stp|svp|merci de|dis|hey)\s+)*"
_COURSES_A = re.compile(
    r"^" + _POLITE + r"(?:ajoute|ajouter|rajoute|rajouter|mets|mettre|met|note|noter|inscris|ecris)\s+"
    r"(?P<items>.+?)\s+(?:a|au|aux|sur|dans)\s+(?:la\s+|ma\s+|notre\s+|les\s+|le\s+|mes\s+)?"
    r"(?:liste\s+(?:de|des)\s+courses|courses|liste)\s*[.!]?$")
_COURSES_B = re.compile(r"^(?:ma\s+)?(?:liste\s+de\s+courses|courses)\s*[:\-]\s*(?P<items>.+)$")
_COURSES_D = re.compile(r"^" + _POLITE + r"(?:acheter|achete)\s+(?P<items>.+)$")
_RAPPEL = re.compile(
    r"^" + _POLITE + r"(?:(?:me\s+)?rappelle[- ]?moi|(?:me\s+)?rappeler|rappel|fais[- ]moi penser|"
    r"n'oublie pas|ne m'oublie pas|n'oublie surtout pas)\s*(?:[:\-]\s*)?")
_NOTE = re.compile(r"^(?:prends\s+une\s+note|prendre\s+une\s+note|note|memo|memorise|retiens)\s*[:\-]\s*(?P<t>.+)$")
_TACHE_A = re.compile(
    r"^(?:(?:ajoute|ajouter|cree|creer)\s+)?(?:une\s+|la\s+)?(?:nouvelle\s+)?tache\b\s*[:\-]?\s*(?P<t>.+)$")
_TACHE_B = re.compile(r"^(?:a faire|todo|to-do)\s*[:\-]\s*(?P<t>.+)$")
_TACHE_C = re.compile(r"^(?:il\s+(?:me\s+|nous\s+)?faut(?:drait)?|faut|je dois|on doit)\s+(?P<t>.+)$")
_LEAD_ARTICLE = re.compile(r"^(?:(?:du|de la|de l|des|un|une|le|la|les|de)\s+|[ld]['’])", re.I)
_LEAD_LINK = re.compile(r"^(?:(?:de|que|qu)\s+|d['’]|qu['’])", re.I)
_SPLIT = re.compile(r"\s*[,;]\s*|\s+et\s+", re.I)
_SECRET_CODE = re.compile(r"\b(?:code|digicode|pin|wifi|mdp)\b")


def _cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def _clean_title(s: str) -> str:
    s = s.strip(" \t.,;:-–—!?")
    s = _LEAD_LINK.sub("", s).strip(" \t.,;:-–—")
    return _cap(s)


def _split_items(raw: str) -> list[str]:
    items: list[str] = []
    for part in _SPLIT.split(raw):
        part = part.strip(" \t.!?;:")
        part = _LEAD_ARTICLE.sub("", part).strip()
        if part and _cap(part) not in items:
            items.append(_cap(part))
    return items


def _slice(text: str, m: re.Match, group: str) -> str:
    return text[m.start(group):m.end(group)]


def parse_command(text: str, now: datetime | None = None) -> ParsedCommand:
    now = now or datetime.now(TZ)
    text = (text or "").strip()
    norm = normalize(text)

    # 1. shopping
    for rx in (_COURSES_A, _COURSES_B, _COURSES_D):
        m = rx.match(norm)
        if m:
            items = _split_items(_slice(text, m, "items"))
            if items:
                return ParsedCommand("courses.ajouter", {"items": items},
                                     "Ajouter à la liste de courses : " + ", ".join(items))

    # 2. reminder
    m = _RAPPEL.match(norm)
    if m:
        d, t, rest = extract_when(text[m.end():], now)
        title = _clean_title(rest)
        if title:
            due = _due_iso(d, t)
            when = "sans date" if d is None else fr_date(d) + (f" à {t:%H:%M}" if t else "")
            return ParsedCommand("rappel.creer", {"title": title, "due": due},
                                 f"Créer le rappel « {title} » ({when})")

    # 3. note
    m = _NOTE.match(norm)
    if m:
        body = _slice(text, m, "t").strip()
        sensitive = classify_sensitivity(body) == SENSIBLE or bool(_SECRET_CODE.search(normalize(body)))
        return ParsedCommand("note.creer", {"text": body, "sensitive": sensitive},
                             "Enregistrer la note" + (" (sensible)" if sensitive else "") + f" : {body}")

    # 4. task
    for rx in (_TACHE_A, _TACHE_B, _TACHE_C):
        m = rx.match(norm)
        if m:
            d, t, rest = extract_when(_slice(text, m, "t"), now)
            title = _clean_title(rest)
            if title:
                due = _due_iso(d, t)
                suffix = "" if d is None else " (échéance : " + fr_date(d) + (f" à {t:%H:%M}" if t else "") + ")"
                return ParsedCommand("tache.creer", {"title": title, "due": due},
                                     f"Créer la tâche « {title} »{suffix}")

    return ParsedCommand(
        "inconnu", {},
        "Je n'ai pas compris cette consigne. Essayez par exemple : « Ajoute du lait aux courses », "
        "« Rappelle-moi demain à 9h d'appeler le garage » ou « Tâche : nettoyer la gouttière ».")
