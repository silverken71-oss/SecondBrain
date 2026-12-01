from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, parse_users
from app.main import create_app
from app.timeutil import TZ

NOW = datetime(2026, 12, 1, 10, 0, tzinfo=TZ)  # a Tuesday


def make_settings(**kw) -> Settings:
    base = dict(demo=True, scheduler=False,
                users=parse_users("papa:admin:tok-admin,maman:adulte:tok-adulte,lea:enfant:tok-enfant"))
    base.update(kw)
    return Settings(**base)


@pytest.fixture
def app():
    return create_app(make_settings(), clock=lambda: NOW)


@pytest.fixture
def client(app):
    return TestClient(app)


def auth(role: str) -> dict:
    return {"Authorization": f"Bearer tok-{role}"}


@pytest.fixture
def admin():
    return auth("admin")


@pytest.fixture
def adulte():
    return auth("adulte")


@pytest.fixture
def enfant():
    return auth("enfant")
