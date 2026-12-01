"""Configuration read from environment variables."""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from .family import parse_family

log = logging.getLogger("secondbrain.config")

ROLES = ("ecran", "enfant", "adulte", "admin")


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "oui", "on"}


def _num(raw, default, cast):
    try:
        return cast(raw) if raw not in (None, "") else default
    except ValueError:
        return default


@dataclass
class Settings:
    demo: bool = False
    data_dir: Path | None = None
    users: dict[str, tuple[str, str]] = field(default_factory=dict)  # token -> (name, role)
    nextcloud_url: str = ""
    caldav_url: str = ""
    nextcloud_user: str = ""
    nextcloud_password: str = ""
    paperless_url: str = ""
    paperless_token: str = ""
    paperless_public_url: str = ""
    mail_accounts: list[dict] = field(default_factory=list)
    ics_urls: list[str] = field(default_factory=list)
    ntfy_url: str = ""
    ntfy_topic: str = ""
    ntfy_token: str = ""
    ollama_url: str = ""
    ollama_model: str = "mistral"
    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-5-5"
    scheduler: bool = True
    web_dir: Path | None = None
    mail_poll_min: int = 30  # SB_MAIL_POLL_MIN
    childcare_default_times: str = "08:00,18:00"  # SB_CHILDCARE_DEFAULT_TIMES: dépose,récupération
    mail_min_per_sorted: float = 0.5  # SB_MAIL_MIN_SORTED : minutes gagnées par mail trié
    mail_min_per_sent: float = 3.0  # SB_MAIL_MIN_SENT : minutes gagnées par brouillon envoyé
    weather_lat: float = 49.2583  # SB_WEATHER_LAT (Reims par défaut)
    weather_lon: float = 4.0317  # SB_WEATHER_LON
    tp_url: str = ""  # SB_TP_URL : adresse de Table & Panier (vide = menu désactivé)
    tp_menu_token: str = ""  # SB_TP_MENU_TOKEN : jeton de lecture du menu
    family: str = ""  # SB_FAMILY: "Nom" or "Nom:#RRGGBB", comma separated

    @property
    def family_members(self) -> list[dict]:
        """[{name, color, initial}] from SB_FAMILY, else SB_USERS names, else the demo family."""
        return parse_family(self.family, self.users, self.demo)

    @property
    def db_path(self) -> str:
        """SQLite path. Demo without SB_DATA_DIR uses an in-memory database."""
        if self.data_dir is None and self.demo:
            return ":memory:"
        base = self.data_dir or Path("data")
        base.mkdir(parents=True, exist_ok=True)
        return str(base / "hub.db")


def parse_users(raw: str) -> dict[str, tuple[str, str]]:
    """Parse 'nom:role:jeton,nom:role:jeton' into {token: (name, role)}."""
    users: dict[str, tuple[str, str]] = {}
    for chunk in (raw or "").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = chunk.split(":", 2)
        if len(parts) != 3 or parts[1] not in ROLES or not parts[2]:
            log.warning("SB_USERS: entrée ignorée (format nom:role:jeton attendu)")
            continue
        users[parts[2]] = (parts[0], parts[1])
    return users


def load_settings(env: dict[str, str] | None = None) -> Settings:
    e = os.environ if env is None else env
    demo = _truthy(e.get("SB_DEMO"))
    users = parse_users(e.get("SB_USERS", ""))
    if demo and not users:
        users = {"demo": ("Démo", "admin")}
    mails: list[dict] = []
    if e.get("SB_MAIL_ACCOUNTS"):
        try:
            mails = list(json.loads(e["SB_MAIL_ACCOUNTS"]))
        except (ValueError, TypeError):
            log.warning("SB_MAIL_ACCOUNTS: JSON invalide, ignoré")
    data_dir = e.get("SB_DATA_DIR")
    web = e.get("SB_WEB_DIR")
    return Settings(
        demo=demo,
        data_dir=Path(data_dir) if data_dir else None,
        users=users,
        nextcloud_url=e.get("SB_NEXTCLOUD_URL", ""),
        caldav_url=e.get("SB_CALDAV_URL", ""),
        nextcloud_user=e.get("SB_NEXTCLOUD_USER", ""),
        nextcloud_password=e.get("SB_NEXTCLOUD_PASSWORD", ""),
        paperless_url=e.get("SB_PAPERLESS_URL", ""),
        paperless_token=e.get("SB_PAPERLESS_TOKEN", ""),
        paperless_public_url=e.get("SB_PAPERLESS_PUBLIC_URL", ""),
        mail_accounts=mails,
        ics_urls=[u.strip() for u in e.get("SB_ICS_URLS", "").split(",") if u.strip()],
        ntfy_url=e.get("SB_NTFY_URL", ""),
        ntfy_topic=e.get("SB_NTFY_TOPIC", ""),
        ntfy_token=e.get("SB_NTFY_TOKEN", ""),
        ollama_url=e.get("SB_OLLAMA_URL", ""),
        ollama_model=e.get("SB_OLLAMA_MODEL", "mistral"),
        anthropic_api_key=e.get("ANTHROPIC_API_KEY", ""),
        claude_model=e.get("SB_CLAUDE_MODEL", "claude-sonnet-5-5"),
        scheduler=e.get("SB_SCHEDULER", "1") != "0",
        web_dir=Path(web) if web else None,
        family=e.get("SB_FAMILY", ""),
        weather_lat=_num(e.get("SB_WEATHER_LAT"), 49.2583, float),
        weather_lon=_num(e.get("SB_WEATHER_LON"), 4.0317, float),
        tp_url=e.get("SB_TP_URL", "").strip(),
        tp_menu_token=e.get("SB_TP_MENU_TOKEN", "").strip(),
        mail_poll_min=max(1, _num(e.get("SB_MAIL_POLL_MIN"), 30, int)),
        childcare_default_times=e.get("SB_CHILDCARE_DEFAULT_TIMES", "08:00,18:00"),
        mail_min_per_sorted=_num(e.get("SB_MAIL_MIN_SORTED"), 0.5, float),
        mail_min_per_sent=_num(e.get("SB_MAIL_MIN_SENT"), 3.0, float),
    )
