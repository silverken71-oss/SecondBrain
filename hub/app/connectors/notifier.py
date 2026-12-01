"""ntfy notifier and a log-only fallback."""
from __future__ import annotations

import logging

import httpx

log = logging.getLogger("secondbrain.notify")

_PRIO = {"min": "1", "low": "2", "default": "3", "high": "4", "urgent": "5"}


class NtfyNotifier:
    def __init__(self, url: str, topic: str, transport: httpx.BaseTransport | None = None,
                 token: str = ""):
        self._endpoint = url.rstrip("/") + "/" + topic
        self._token = token
        self._transport = transport

    def send(self, title: str, body: str, priority: str = "default") -> None:
        headers = {"Title": title,
                   "Priority": _PRIO.get(priority, "3")}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        try:
            with httpx.Client(timeout=10, transport=self._transport) as c:
                c.post(self._endpoint, content=body.encode("utf-8"), headers=_ascii_headers(headers))
        except httpx.HTTPError as exc:
            log.warning("ntfy: %s", type(exc).__name__)


def _ascii_headers(h: dict) -> dict:
    """HTTP headers must be latin-1 safe; RFC 2047 encode the title when needed."""
    from email.header import Header

    out = dict(h)
    try:
        out["Title"].encode("ascii")
    except UnicodeEncodeError:
        out["Title"] = Header(out["Title"], "utf-8").encode()
    return out


class LogNotifier:
    def __init__(self):
        self.sent: list[dict] = []

    def send(self, title: str, body: str, priority: str = "default") -> None:
        self.sent.append({"title": title, "body": body, "priority": priority})
        log.info("notification (journal) priority=%s title=%s", priority, title)
