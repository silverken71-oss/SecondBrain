"""Hybrid AI router (architecture section 3.2).

1. classify_sensitivity(text, tags) -> SENSIBLE | NORMAL
2. SENSIBLE -> ollama if configured, else no AI (fixed template)
3. NORMAL -> claude if API key, else ollama, else no AI
4. Every call is logged (provider + level), never the content.
"""
from __future__ import annotations

import logging
import re
import unicodedata
from typing import Iterable

SENSIBLE = "SENSIBLE"
NORMAL = "NORMAL"

log = logging.getLogger("secondbrain.ai")

# Fixed polite reply used when no AI provider is allowed/available.
FALLBACK_REPLY = (
    "Bonjour,\n\n"
    "Merci pour votre message. Je l'ai bien reçu et je reviens vers vous dès que possible.\n\n"
    "Cordialement"
)

_IBAN = re.compile(r"\b[A-Za-z]{2}\d{2}(?:[ ]?[A-Za-z0-9]{4}){3,7}(?:[ ]?[A-Za-z0-9]{1,4})?\b")
_SECU = re.compile(r"\b[12]\d{12,14}\b")
_SECU_SPACED = re.compile(r"\b[12](?:[ .]?\d){12,14}\b")
# Patterns applied on accent-stripped lowercase text.
_KEYWORDS = re.compile(
    r"\b(?:iban|bic|passeport|passport|carte d.?identite|carte nationale d.?identite|cni|"
    r"sante|medica\w*|medecin\w*|ordonnance|diagnostic|"
    r"impot|impots|avis d.?imposition|"
    r"banque|bancaire|releve de compte|releve bancaire|"
    r"mot de passe|mots de passe|password|mdp|"
    r"enfant mineur|mineur|mineure)\b"
)


def _strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn").lower()


def classify_sensitivity(text: str, tags: Iterable[str] | None = None) -> str:
    """Return SENSIBLE when a Paperless tag 'sensible' or a sensitive pattern is present."""
    if any(t.strip().lower() == "sensible" for t in (tags or [])):
        return SENSIBLE
    text = text or ""
    if _IBAN.search(text) or _SECU.search(text) or _SECU_SPACED.search(text):
        return SENSIBLE
    if _KEYWORDS.search(_strip_accents(text)):
        return SENSIBLE
    return NORMAL


class AIRouter:
    """Selects a provider and calls it. `claude` and `ollama` are LLM objects or None."""

    def __init__(self, ollama=None, claude=None):
        self.ollama = ollama
        self.claude = claude

    def select(self, level: str) -> str:
        if level == SENSIBLE:
            return "ollama" if self.ollama else "none"
        if self.claude:
            return "claude"
        if self.ollama:
            return "ollama"
        return "none"

    def complete(self, prompt: str, system: str = "", tags: Iterable[str] | None = None,
                 level: str | None = None) -> tuple[str | None, str, str]:
        """Return (text or None, provider, level). Text is None when no AI is used/available."""
        level = level or classify_sensitivity(prompt, tags)
        provider = self.select(level)
        # Log provider and level only: never the prompt or the answer.
        log.info("ai_call provider=%s level=%s", provider, level)
        if provider == "none":
            return None, "none", level
        llm = self.ollama if provider == "ollama" else self.claude
        try:
            return llm.complete(prompt, system), provider, level
        except Exception as exc:
            log.warning("ai_error provider=%s level=%s error=%s", provider, level, type(exc).__name__)
            return None, "none", level
