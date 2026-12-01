"""FastAPI application: REST API under /api, static PWA at /."""
from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import timedelta
from pathlib import Path
from typing import Callable

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__, services
from .auth import Principal, require
from .config import Settings, load_settings
from .connectors.base import ConnectorError
from .family import find_member
from .context import AppContext, build_context
from .scheduler import scheduler_loop

log = logging.getLogger("secondbrain")

SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                               "frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    due: str | None = None
    list: str = "Tâches"
    who: str | None = None


class ShoppingIn(BaseModel):
    items: list[str] = Field(min_length=1)


class DraftIn(BaseModel):
    instructions: str | None = None


class HouseItemIn(BaseModel):
    name: str = Field(min_length=1)
    room: str | None = None
    brand: str | None = None
    purchase_date: str | None = None
    warranty_end: str | None = None
    notes: str | None = None


class MaintenanceIn(BaseModel):
    title: str = Field(min_length=1)
    every_days: int = Field(gt=0, le=3650)
    item_id: int | None = None
    last_done: str | None = None
    next_due: str | None = None


class TripIn(BaseModel):
    title: str = Field(min_length=1)
    start: str | None = None
    end: str | None = None
    destination: str | None = None
    bookings: list = Field(default_factory=list)


class CommandIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    dry_run: bool = True


def create_app(settings: Settings | None = None, clock: Callable | None = None,
               ctx: AppContext | None = None) -> FastAPI:
    settings = settings or load_settings()
    ctx = ctx or build_context(settings, clock)

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        task = asyncio.create_task(scheduler_loop(ctx)) if ctx.settings.scheduler else None
        yield
        if task:
            task.cancel()

    app = FastAPI(title="SecondBrain Hub", version=__version__, lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url="/api/openapi.json")
    app.state.ctx = ctx
    # CORS is deliberately NOT enabled: the PWA is served from the same origin.

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        for k, v in SECURITY_HEADERS.items():
            response.headers.setdefault(k, v)
        return response

    @app.exception_handler(ConnectorError)
    async def connector_error(_req, exc: ConnectorError):
        return JSONResponse({"detail": str(exc)}, status_code=502)

    Child = Depends(require("enfant"))
    Adult = Depends(require("adulte"))

    # ------------------------------------------------------------------ basics
    @app.get("/api/health")
    def health():
        return {"status": "ok", "demo": ctx.settings.demo, "version": __version__}

    @app.get("/api/me")
    def me(user: Principal = Child):
        return {"name": user.name, "role": user.role}

    @app.get("/api/family")
    def family(user: Principal = Child):
        return ctx.settings.family_members

    @app.get("/api/dashboard")
    def dashboard(user: Principal = Child):
        return services.build_dashboard(ctx, user.role)

    @app.get("/api/today")
    def today(user: Principal = Child):
        return services.build_today(ctx, user.role)

    @app.get("/api/sync")
    def sync(user: Principal = Child):
        return services.build_sync(ctx, user.role)

    # ------------------------------------------------------------------ tasks
    @app.get("/api/tasks")
    def list_tasks(list_name: str = Query("Tâches", alias="list"), user: Principal = Child):
        return ctx.tasks.list_tasks(list_name)

    @app.post("/api/tasks")
    def add_task(body: TaskIn, user: Principal = Child):
        if user.is_child and body.list not in ("Tâches", "Courses"):
            raise HTTPException(403, "Accès refusé : les comptes enfants ne peuvent créer que leurs tâches.")
        who = None
        if body.who and body.who.strip():
            who = find_member(ctx.settings.family_members, body.who)
            if who is None:
                raise HTTPException(422, f"« {body.who.strip()} » n'est pas un membre de la famille.")
        if body.list == "Courses":
            who = None
        task = ctx.tasks.add_task(body.title.strip(), body.due, body.list, reminder=body.list == "Rappels",
                                  who=who)
        ctx.db.set_task_owner(task["id"], user.name)
        return task

    @app.post("/api/tasks/{task_id}/done")
    def done_task(task_id: str, user: Principal = Child):
        if user.role == "enfant" and ctx.db.task_owner(task_id) != user.name:  # shared screen may tick family tasks
            in_shopping = any(t["id"] == task_id for t in ctx.tasks.list_tasks("Courses"))
            if not in_shopping:
                raise HTTPException(403, "Accès refusé : vous ne pouvez terminer que vos propres tâches.")
        return ctx.tasks.complete_task(task_id)

    # ------------------------------------------------------------------ shopping
    @app.post("/api/shopping/{item_id}/done")
    def done_shopping(item_id: str, user: Principal = Child):
        if not any(t["id"] == item_id for t in ctx.tasks.list_tasks("Courses")):
            raise HTTPException(404, "Article introuvable dans la liste de courses.")
        return ctx.tasks.complete_task(item_id)

    @app.get("/api/shopping")
    def get_shopping(user: Principal = Child):
        return services.shopping_items(ctx)

    @app.post("/api/shopping")
    def add_shopping(body: ShoppingIn, user: Principal = Child):
        for item in body.items:
            if item.strip():
                ctx.tasks.add_task(item.strip(), None, "Courses")
        return services.shopping_items(ctx)

    # ------------------------------------------------------------------ calendar
    @app.get("/api/calendar")
    def calendar(days: int = Query(7, ge=1, le=90), user: Principal = Child):
        start = ctx.clock().date()
        return services.with_who(ctx, ctx.calendar.list_events(start, start + timedelta(days=days)))

    # ------------------------------------------------------------------ mails
    @app.get("/api/mails")
    def mails(user: Principal = Adult):
        out: list[dict] = []
        for name, box in ctx.mailboxes.items():
            try:
                out.extend(box.list_actionable(20))
            except ConnectorError as exc:
                log.warning("mail account %s unavailable: %s", name, exc)
        return out

    @app.post("/api/mails/{account}/{mail_id}/draft")
    def draft(account: str, mail_id: str, body: DraftIn | None = None, user: Principal = Adult):
        return services.make_draft(ctx, account, mail_id, body.instructions if body else None)

    # ------------------------------------------------------------------ documents
    @app.get("/api/documents")
    def documents(q: str = "", user: Principal = Adult):
        return ctx.docs.search(q) if q.strip() else ctx.docs.recent(20)

    @app.get("/api/documents/expiring")
    def documents_expiring(days: int = Query(60, ge=1, le=3650), user: Principal = Adult):
        return ctx.docs.expiring(days)

    # ------------------------------------------------------------------ house
    @app.get("/api/house/items")
    def house_items(user: Principal = Child):
        return ctx.db.list_house_items()

    @app.post("/api/house/items")
    def add_house_item(body: HouseItemIn, user: Principal = Adult):
        return ctx.db.add_house_item(**body.model_dump())

    @app.get("/api/house/maintenance")
    def maintenance(user: Principal = Adult):
        return ctx.db.list_maintenance()

    @app.post("/api/house/maintenance")
    def add_maintenance(body: MaintenanceIn, user: Principal = Adult):
        return ctx.db.add_maintenance(body.title, body.every_days, ctx.clock().date(), body.item_id,
                                      body.last_done, body.next_due)

    @app.post("/api/house/maintenance/{mid}/done")
    def maintenance_done(mid: int, user: Principal = Adult):
        m = ctx.db.mark_maintenance_done(mid, ctx.clock().date())
        if not m:
            raise HTTPException(404, "Entretien introuvable.")
        return m

    # ------------------------------------------------------------------ trips
    @app.get("/api/trips")
    def trips(user: Principal = Adult):
        return ctx.db.list_trips()

    @app.post("/api/trips")
    def add_trip(body: TripIn, user: Principal = Adult):
        return ctx.db.add_trip(**body.model_dump())

    @app.post("/api/trips/{tid}/checklist")
    def trip_checklist(tid: int, user: Principal = Adult):
        trip = ctx.db.get_trip(tid)
        if not trip:
            raise HTTPException(404, "Voyage introuvable.")
        return ctx.db.set_checklist(tid, services.trip_checklist(trip))

    # ------------------------------------------------------------------ commands
    @app.post("/api/commands")
    def commands(body: CommandIn, user: Principal = Child):
        return services.run_command(ctx, user, body.text, body.dry_run)

    # ------------------------------------------------------------------ static PWA
    web = ctx.settings.web_dir or Path(__file__).resolve().parent.parent / "web"
    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app


def __getattr__(name: str):
    """Lazy `app` so that `uvicorn app.main:app` builds it from the environment on demand."""
    if name == "app":
        global _app
        if _app is None:
            _app = create_app()
        return _app
    raise AttributeError(name)


_app: FastAPI | None = None
