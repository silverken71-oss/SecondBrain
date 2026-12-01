"""Application context: wires settings to connectors."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from .ai.llm import AnthropicLLM, OllamaLLM
from .ai.router import AIRouter
from .config import Settings
from .connectors.base import Unconfigured
from .connectors.caldav_store import CalDavCalendarStore, CalDavTaskStore, caldav_url, make_client
from .connectors.demo import (DemoCalendar, DemoDocuments, DemoNotifier, DemoTaskStore,
                              demo_mailboxes, seed_demo_db)
from .connectors.ics import CompositeCalendar, IcsCalendarStore
from .connectors.imap_mail import ImapMailBox
from .connectors.notifier import LogNotifier, NtfyNotifier
from .connectors.paperless import PaperlessStore
from .connectors.tableetpanier import DemoMenu, TablePanierMenu
from .connectors.weather import DemoWeather, OpenMeteoWeather
from .db import Database
from .kids import seed_demo_kids
from .stocks import seed_demo_stocks
from .timeutil import now_paris

log = logging.getLogger("secondbrain.context")


@dataclass
class AppContext:
    settings: Settings
    db: Database
    tasks: Any
    calendar: Any
    docs: Any
    mailboxes: dict[str, Any]
    notifier: Any
    router: AIRouter
    clock: Callable[[], datetime]
    weather: Any = None  # .forecast(now) -> dict
    menu: Any = None  # .menu() -> dict ; None = Table & Panier non configuré


def build_router(s: Settings) -> AIRouter:
    ollama = OllamaLLM(s.ollama_url, s.ollama_model) if s.ollama_url else None
    claude = AnthropicLLM(s.anthropic_api_key, s.claude_model) if s.anthropic_api_key else None
    return AIRouter(ollama=ollama, claude=claude)


def build_context(settings: Settings, clock: Callable[[], datetime] | None = None) -> AppContext:
    clock = clock or now_paris
    db = Database(settings.db_path)
    router = build_router(settings)
    today = clock().date()

    if settings.demo:
        if not db.list_house_items():
            seed_demo_db(db, today)
        ctx = AppContext(settings, db, DemoTaskStore(today, settings.family_members), DemoCalendar(today),
                         DemoDocuments(today), demo_mailboxes(today), DemoNotifier(), router, clock,
                         DemoWeather(), DemoMenu())
        seed_demo_kids(ctx)
        seed_demo_stocks(ctx)
        from .demo_mail import seed_demo_mail  # lazy: avoids an import cycle
        seed_demo_mail(ctx)
        return ctx

    dav_url = caldav_url(settings.nextcloud_url, settings.caldav_url)
    client = make_client(dav_url, settings.nextcloud_user, settings.nextcloud_password) \
        if dav_url and settings.nextcloud_user else None
    tasks = CalDavTaskStore(client, settings.family_members) if client else Unconfigured("Serveur de tâches (CalDAV)")
    stores = []
    if client:
        stores.append(CalDavCalendarStore(client))
    if settings.ics_urls:
        stores.append(IcsCalendarStore(settings.ics_urls))
    calendar = CompositeCalendar(stores) if stores else Unconfigured("L'agenda")
    docs = PaperlessStore(settings.paperless_url, settings.paperless_token,
                          public_url=settings.paperless_public_url) if settings.paperless_url \
        else Unconfigured("Paperless")
    boxes: dict[str, Any] = {}
    for cfg in settings.mail_accounts:
        try:
            boxes[cfg["name"]] = ImapMailBox.from_config(cfg)
        except (KeyError, ValueError):
            log.warning("SB_MAIL_ACCOUNTS: compte invalide ignoré")
    notifier = NtfyNotifier(settings.ntfy_url, settings.ntfy_topic, token=settings.ntfy_token) \
        if settings.ntfy_url and settings.ntfy_topic else LogNotifier()
    weather = OpenMeteoWeather(settings.weather_lat, settings.weather_lon)
    menu = TablePanierMenu(settings.tp_url, settings.tp_menu_token) if settings.tp_url and settings.tp_menu_token else None
    return AppContext(settings, db, tasks, calendar, docs, boxes, notifier, router, clock, weather, menu)
