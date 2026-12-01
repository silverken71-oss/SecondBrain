"""Connector interfaces (section 3.1 of the architecture contract)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Protocol, runtime_checkable


class ConnectorError(Exception):
    """A connector failed or is not configured. The message is user-facing (French)."""


@runtime_checkable
class TaskStore(Protocol):
    def list_lists(self) -> list[str]: ...
    def list_tasks(self, list_name: str) -> list[dict]: ...
    def add_task(self, title: str, due: str | None = None, list_name: str = "Tâches",
                 reminder: bool = False, who: str | None = None) -> dict: ...
    def complete_task(self, task_id: str) -> dict: ...


@runtime_checkable
class CalendarStore(Protocol):
    def list_events(self, start: datetime | date, end: datetime | date) -> list[dict]: ...


@runtime_checkable
class DocumentStore(Protocol):
    def search(self, q: str) -> list[dict]: ...
    def recent(self, n: int = 20) -> list[dict]: ...
    def expiring(self, days: int = 60) -> list[dict]: ...


@runtime_checkable
class MailBox(Protocol):
    name: str

    def list_actionable(self, n: int = 20) -> list[dict]: ...
    def get(self, mail_id: str) -> dict: ...
    def save_draft(self, mail_id: str, body: str) -> str: ...


@runtime_checkable
class Notifier(Protocol):
    def send(self, title: str, body: str, priority: str = "default") -> None: ...


class Unconfigured:
    """Placeholder for a connector without configuration: every call raises ConnectorError."""

    def __init__(self, label: str):
        self._label = label

    def __getattr__(self, item):
        if item.startswith("_"):
            raise AttributeError(item)

        def _fail(*_a, **_k):
            raise ConnectorError(f"{self._label} n'est pas configuré.")

        return _fail
