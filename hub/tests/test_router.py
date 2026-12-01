import json
import logging

import httpx
import pytest

from app.ai.llm import AnthropicLLM, OllamaLLM
from app.ai.router import FALLBACK_REPLY, NORMAL, SENSIBLE, AIRouter, classify_sensitivity


class Fake:
    def __init__(self, text):
        self.text, self.calls = text, []

    def complete(self, prompt, system=""):
        self.calls.append(prompt)
        return self.text


@pytest.mark.parametrize("text,tags,expected", [
    ("Facture EDF novembre", [], NORMAL),
    ("Réponse au garage pour le devis", [], NORMAL),
    ("Mon IBAN FR7630006000011234567890189", [], SENSIBLE),
    ("n° sécu 185057800608436", [], SENSIBLE),
    ("1 85 05 78 006 084 36", [], SENSIBLE),
    ("Renouvellement du passeport", [], SENSIBLE),
    ("Carte d'identité de Léa", [], SENSIBLE),
    ("Résultats d'analyses médicales", [], SENSIBLE),
    ("Ordonnance du Dr Martin", [], SENSIBLE),
    ("Avis d'imposition 2025", [], SENSIBLE),
    ("Relevé de compte bancaire", [], SENSIBLE),
    ("Mon mot de passe wifi", [], SENSIBLE),
    ("Inscription de mon enfant mineur", [], SENSIBLE),
    ("Un document tout à fait banal", ["Sensible"], SENSIBLE),
    ("Un document tout à fait banal", ["factures"], NORMAL),
])
def test_classify(text, tags, expected):
    assert classify_sensitivity(text, tags) == expected


def test_provider_selection():
    o, c = Fake("o"), Fake("c")
    assert AIRouter(o, c).select(SENSIBLE) == "ollama"
    assert AIRouter(None, c).select(SENSIBLE) == "none"  # never Claude for sensitive
    assert AIRouter(o, c).select(NORMAL) == "claude"
    assert AIRouter(o, None).select(NORMAL) == "ollama"
    assert AIRouter().select(NORMAL) == "none"


def test_sensitive_never_reaches_claude():
    o, c = Fake("local"), Fake("cloud")
    text, prov, level = AIRouter(o, c).complete("Mon passeport expire", level=None)
    assert (text, prov, level) == ("local", "ollama", SENSIBLE)
    assert c.calls == []
    text, prov, _ = AIRouter(None, c).complete("Mon passeport expire")
    assert text is None and prov == "none" and c.calls == []


def test_logs_provider_and_level_only(caplog):
    secret = "SECRET-CONTENT-XYZ passeport"
    with caplog.at_level(logging.INFO, logger="secondbrain.ai"):
        AIRouter(Fake("answer-ABC"), None).complete(secret)
    assert "provider=ollama" in caplog.text and "level=SENSIBLE" in caplog.text
    assert "SECRET-CONTENT" not in caplog.text and "answer-ABC" not in caplog.text


def test_llm_failure_falls_back_to_none():
    class Boom:
        def complete(self, *_):
            raise RuntimeError("down")
    assert AIRouter(None, Boom()).complete("bonjour")[1] == "none"


def test_fallback_template_is_french():
    assert "Cordialement" in FALLBACK_REPLY


def test_anthropic_request_shape():
    seen = {}

    def handler(req: httpx.Request):
        seen["url"] = str(req.url)
        seen["headers"] = req.headers
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"content": [{"type": "text", "text": "Bonjour"}]})

    llm = AnthropicLLM("k", "claude-sonnet-5-5", transport=httpx.MockTransport(handler))
    assert llm.complete("salut", "sys") == "Bonjour"
    assert seen["url"] == "https://api.anthropic.com/v1/messages"
    assert seen["headers"]["anthropic-version"] == "2023-06-01"
    assert seen["headers"]["x-api-key"] == "k"
    assert seen["body"]["model"] == "claude-sonnet-5-5" and seen["body"]["system"] == "sys"


def test_ollama_request_shape():
    def handler(req: httpx.Request):
        assert req.url.path == "/api/generate"
        assert json.loads(req.content)["stream"] is False
        return httpx.Response(200, json={"response": " ok "})

    assert OllamaLLM("http://o:11434", "m", transport=httpx.MockTransport(handler)).complete("x") == "ok"
