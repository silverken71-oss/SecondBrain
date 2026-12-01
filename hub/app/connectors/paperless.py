"""Paperless-ngx REST connector (Token auth)."""
from __future__ import annotations

import logging
from datetime import date, timedelta

import httpx

from ..ai.router import SENSIBLE, classify_sensitivity
from ..timeutil import as_date
from .base import ConnectorError

log = logging.getLogger("secondbrain.paperless")

# Custom field names (case-insensitive) that hold an expiry date.
EXPIRY_FIELDS = {"expiration", "echeance", "échéance", "expire", "date d'expiration"}


class PaperlessStore:
    def __init__(self, base_url: str, token: str, transport: httpx.BaseTransport | None = None,
                 today=date.today, public_url: str = ""):
        self._base = base_url.rstrip("/")
        # URL shown to users (internal docker URL is not reachable from phones)
        self._public = (public_url or base_url).rstrip("/")
        self._client = httpx.Client(base_url=self._base, timeout=20, transport=transport,
                                    headers={"Authorization": f"Token {token}",
                                             "Accept": "application/json; version=5"})
        self._tags: dict[int, str] | None = None
        self._fields: dict[int, str] | None = None
        self._today = today

    def _get(self, path: str, **params) -> dict:
        try:
            r = self._client.get(path, params=params)
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("Paperless: %s", type(exc).__name__)
            raise ConnectorError("Paperless est injoignable ou refuse l'accès.") from exc

    def _map(self, path: str) -> dict[int, str]:
        out: dict[int, str] = {}
        page = 1
        while True:
            data = self._get(path, page=page, page_size=100)
            out.update({int(x["id"]): x["name"] for x in data.get("results", [])})
            if not data.get("next"):
                return out
            page += 1

    def _tag_names(self) -> dict[int, str]:
        if self._tags is None:
            self._tags = self._map("/api/tags/")
        return self._tags

    def _field_names(self) -> dict[int, str]:
        if self._fields is None:
            try:
                self._fields = self._map("/api/custom_fields/")
            except ConnectorError:
                self._fields = {}
        return self._fields

    def _to_doc(self, d: dict) -> dict:
        names = self._tag_names()
        tags = [names.get(t, str(t)) for t in d.get("tags", [])]
        title = d.get("title", "")
        sensitive = classify_sensitivity(title, tags) == SENSIBLE
        expires = None
        fields = self._field_names()
        for cf in d.get("custom_fields", []) or []:
            if fields.get(cf.get("field"), "").lower() in EXPIRY_FIELDS and cf.get("value"):
                expires = str(cf["value"])[:10]
        out = {"id": str(d["id"]), "title": title, "tags": tags,
               "created": str(d.get("created", ""))[:10],
               "url": f"{self._public}/documents/{d['id']}/details", "sensitive": sensitive}
        if expires:
            out["expires"] = expires
        return out

    def search(self, q: str) -> list[dict]:
        data = self._get("/api/documents/", query=q, page_size=25)
        return [self._to_doc(d) for d in data.get("results", [])]

    def recent(self, n: int = 20) -> list[dict]:
        data = self._get("/api/documents/", ordering="-created", page_size=n)
        return [self._to_doc(d) for d in data.get("results", [])]

    def expiring(self, days: int = 60) -> list[dict]:
        limit = self._today() + timedelta(days=days)
        data = self._get("/api/documents/", ordering="-created", page_size=200)
        docs = [self._to_doc(d) for d in data.get("results", [])]
        res = [d for d in docs if d.get("expires") and as_date(d["expires"]) <= limit]
        return sorted(res, key=lambda d: d["expires"])

    def _ensure_tag(self, name: str) -> int:
        for tid, n in self._tag_names().items():
            if n.lower() == name.lower():
                return tid
        try:
            r = self._client.post("/api/tags/", json={"name": name})
            r.raise_for_status()
            tid = int(r.json()["id"])
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise ConnectorError("Paperless refuse la création de l'étiquette.") from exc
        self._tag_names()[tid] = name
        return tid

    def upload(self, filename: str, data: bytes, title: str | None = None, tags: list[str] | None = None) -> dict:
        """POST /api/documents/post_document/ (multipart). Tags are created when missing."""
        ids = [self._ensure_tag(t) for t in (tags or [])]
        form = {"title": title or filename, "tags": [str(i) for i in ids]}
        try:
            r = self._client.post("/api/documents/post_document/", data=form,
                                  files={"document": (filename, data, "application/pdf")})
            r.raise_for_status()
        except httpx.HTTPError as exc:
            log.warning("Paperless upload: %s", type(exc).__name__)
            raise ConnectorError("Paperless a refusé le document.") from exc
        return {"uploaded": True, "task": r.text.strip().strip('"')}
