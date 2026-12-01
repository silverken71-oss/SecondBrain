"""Family members ("qui fait quoi"): configuration, colors and assignee detection."""
from __future__ import annotations

import re
import unicodedata

# Post-it palette, used in order for members without an explicit color.
PALETTE = ("#FFE45C", "#FF9EBB", "#8FD3FF", "#A8EB8F", "#FFB870", "#C9A7FF")
DEMO_FAMILY = ("Paul", "Claire", "Léa")
FAMILY_ROLES = ("admin", "adulte", "enfant")
_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")


def norm(text: str) -> str:
    """Lowercase and strip accents (for case/accent-insensitive matching)."""
    base = unicodedata.normalize("NFD", text or "")
    return "".join(c for c in base if not unicodedata.combining(c)).casefold().strip()


def _member(name: str, color: str) -> dict:
    return {"name": name, "color": color.upper(), "initial": name[:1].upper()}


def parse_family(raw: str = "", users: dict | None = None, demo: bool = False) -> list[dict]:
    """SB_FAMILY 'Nom' or 'Nom:#RRGGBB' list; fallback: SB_USERS names (not ecran), or the demo family."""
    entries: list[tuple[str, str | None]] = []
    for chunk in (raw or "").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        name, _, color = chunk.partition(":")
        name, color = name.strip(), color.strip()
        if name:
            entries.append((name, color if _COLOR.match(color) else None))
    if not entries:
        if demo:
            entries = [(n, None) for n in DEMO_FAMILY]
        else:
            entries = [(n[:1].upper() + n[1:], None)
                       for n, role in (users or {}).values() if role in FAMILY_ROLES and n]
    out: list[dict] = []
    seen: set[str] = set()
    for name, color in entries:
        if norm(name) in seen:
            continue
        seen.add(norm(name))
        out.append(_member(name, color or PALETTE[len(out) % len(PALETTE)]))
    return out


def find_member(family: list[dict], name: str | None) -> str | None:
    """Canonical member name for `name` (case/accent-insensitive), else None."""
    n = norm(name or "")
    for m in family:
        if norm(m["name"]) == n:
            return m["name"]
    return None


def _word_in(name: str, text: str) -> bool:
    return re.search(rf"(?<!\w){re.escape(norm(name))}(?!\w)", norm(text)) is not None


def _paren_in(name: str, text: str) -> bool:
    return re.search(rf"\(\s*{re.escape(norm(name))}\s*\)", norm(text)) is not None


def task_who(family: list[dict], categories: list[str] | None, title: str) -> str | None:
    """Member from VTODO categories first, else from a '(Nom)' in the title."""
    for cat in categories or []:
        for m in family:
            if _word_in(m["name"], cat):
                return m["name"]
    for m in family:
        if _paren_in(m["name"], title or ""):
            return m["name"]
    return None


def event_who(family: list[dict], calendar: str | None, title: str) -> str | None:
    found = find_member(family, calendar)
    if found:
        return found
    for m in family:
        if _word_in(m["name"], title or "") or _paren_in(m["name"], title or ""):
            return m["name"]
    return None


def _clean(s: str) -> str:
    s = s.strip(" \t.,;:-–—!?")
    return s[:1].upper() + s[1:]


def extract_assignee(text: str, family: list[dict]) -> tuple[str | None, str]:
    """Detect '… pour Nom' (end), 'Nom doit …', 'Nom : …', 'à Nom de …'. Returns (member, remaining text)."""
    if not family or not text:
        return None, text
    from .commands.parser import normalize  # same-length accent-stripped copy

    names = "|".join(re.escape(normalize(m["name"])) for m in sorted(family, key=lambda m: -len(m["name"])))
    n = normalize(text)
    patterns = (
        (rf"\s+pour\s+(?P<n>{names})\s*[.!?]*\s*$", "end"),
        (rf"^\s*(?P<n>{names})\s+doit\s+(?P<r>.+)$", "rest"),
        (rf"^\s*(?P<n>{names})\s*:\s*(?P<r>.+)$", "rest"),
        (rf"^\s*a\s+(?P<n>{names})\s+de\s+(?P<r>.+)$", "rest"),
    )
    for rx, kind in patterns:
        m = re.search(rx, n)
        if not m:
            continue
        who = find_member(family, text[m.start("n"):m.end("n")])
        rest = text[:m.start()] if kind == "end" else text[m.start("r"):m.end("r")]
        rest = _clean(rest)
        if who and rest:
            return who, rest
    return None, text
