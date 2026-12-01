"""LLM providers: Anthropic Messages API and Ollama, both through httpx."""
from __future__ import annotations

import httpx

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"


class AnthropicLLM:
    def __init__(self, api_key: str, model: str, transport: httpx.BaseTransport | None = None):
        self._key = api_key
        self._model = model
        self._transport = transport

    def complete(self, prompt: str, system: str = "") -> str:
        body = {"model": self._model, "max_tokens": 1024,
                "messages": [{"role": "user", "content": prompt}]}
        if system:
            body["system"] = system
        with httpx.Client(timeout=60, transport=self._transport) as c:
            r = c.post(ANTHROPIC_URL, json=body, headers={
                "x-api-key": self._key, "anthropic-version": "2023-06-01",
                "content-type": "application/json"})
            r.raise_for_status()
            data = r.json()
        return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text").strip()


class OllamaLLM:
    def __init__(self, url: str, model: str, transport: httpx.BaseTransport | None = None):
        self._url = url.rstrip("/")
        self._model = model
        self._transport = transport

    def complete(self, prompt: str, system: str = "") -> str:
        body = {"model": self._model, "prompt": prompt, "stream": False}
        if system:
            body["system"] = system
        with httpx.Client(timeout=120, transport=self._transport) as c:
            r = c.post(self._url + "/api/generate", json=body)
            r.raise_for_status()
            return str(r.json().get("response", "")).strip()
