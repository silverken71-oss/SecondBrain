"""FastAPI application: REST API under /api, static PWA at /."""
from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import timedelta
from pathlib import Path
from typing import Callable

from fastapi.exceptions import RequestValidationError
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from typing import Literal

from . import __version__, bills, kids, mailflow, pro, services, stocks
from .auth import Principal, require
from .config import Settings, load_settings
from .connectors.base import ConnectorError
from .family import find_member
from .context import AppContext, build_context
from .scheduler import mail_loop, scheduler_loop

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


class CareDay(BaseModel):
    weekday: int = Field(ge=0, le=6)
    drop_by: str | None = Field(None, max_length=40)
    pick_by: str | None = Field(None, max_length=40)
    place: str | None = Field(None, max_length=60)
    drop_time: str | None = None
    pick_time: str | None = None


class PatternIn(BaseModel):
    child: str = Field(max_length=40)
    days: list[CareDay] = Field(max_length=7)


class ExceptionIn(BaseModel):
    date: str
    child: str = Field(max_length=40)
    drop_by: str | None = Field(None, max_length=40)
    pick_by: str | None = Field(None, max_length=40)
    place: str | None = Field(None, max_length=60)
    note: str | None = Field(None, max_length=140)


class StepIn(BaseModel):
    id: int | None = Field(None, ge=1)
    label: str = Field(min_length=1, max_length=40)
    icon: str

    @field_validator("icon")
    @classmethod
    def _icon(cls, v: str) -> str:
        if v not in kids.ICONS:
            raise ValueError("pictogramme inconnu (" + ", ".join(kids.ICONS) + ")")
        return v


class RoutineIn(BaseModel):
    id: int | None = Field(None, ge=1)
    name: str = Field(min_length=1, max_length=40)
    child: str = Field(max_length=40)
    steps: list[StepIn] = Field(max_length=12)


class RewardIn(BaseModel):
    child: str = Field(max_length=40)
    target: int | None = Field(None, ge=0, le=200)  # 0/null: supprime l'objectif
    label: str | None = Field(None, max_length=60)


class ChoreIn(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    every_days: int | None = Field(None, ge=1, le=365)
    weekdays: list[int] | None = Field(None, max_length=7)
    rotation: list[str] = Field(min_length=1, max_length=6)

    @field_validator("weekdays")
    @classmethod
    def _wd(cls, v):
        if v is not None and any(not 0 <= d <= 6 for d in v):
            raise ValueError("jours de la semaine entre 0 (lundi) et 6 (dimanche)")
        return v


class AcceptIn(BaseModel):
    edits: dict = Field(default_factory=dict)


class SendIn(BaseModel):
    body: str = Field(max_length=20000)
    confirm: bool = False


class RegenerateIn(BaseModel):
    instructions: str = Field("", max_length=1000)


class BillIn(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    amount: float | None = Field(None, ge=0)
    due: str | None = None
    recurrence: str | None = None


class ProExceptionIn(BaseModel):
    member: str = Field(max_length=40)
    date: str
    start: str | None = None
    end: str | None = None
    label: str | None = Field(None, max_length=60)
    off: bool = False


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=140)
    pinned: bool = False
    days: int = Field(3, ge=1, le=30)


class StockIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    category: Literal["Bébé", "Pharmacie", "Ménager", "Épicerie"]
    level: Literal["ok", "bas", "vide"] = "ok"
    auto_add: bool = True


class LevelIn(BaseModel):
    level: Literal["ok", "bas", "vide"]


def create_app(settings: Settings | None = None, clock: Callable | None = None,
               ctx: AppContext | None = None) -> FastAPI:
    settings = settings or load_settings()
    ctx = ctx or build_context(settings, clock)

    @contextlib.asynccontextmanager
    async def lifespan(app: FastAPI):
        tasks = []
        if ctx.settings.scheduler:
            tasks.append(asyncio.create_task(scheduler_loop(ctx)))
            if ctx.mailboxes and not ctx.settings.demo:
                tasks.append(asyncio.create_task(mail_loop(ctx)))
        yield
        for t in tasks:
            t.cancel()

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

    @app.exception_handler(RequestValidationError)
    async def invalid_input(_req, exc: RequestValidationError):
        errs = [f"{'.'.join(str(p) for p in e['loc'] if p != 'body')} : {e['msg']}" for e in exc.errors()]
        return JSONResponse({"detail": "Données invalides — " + " ; ".join(errs)}, status_code=422)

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
        return services.build_dashboard(ctx, user.role, user.name)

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

    # ------------------------------------------------------------------ décisions (mails triés)
    @app.get("/api/decisions")
    def get_decisions(status: str = "pending", user: Principal = Adult):
        return mailflow.list_decisions(ctx, user, status)

    @app.post("/api/decisions/refresh")
    def refresh_decisions(user: Principal = Adult):
        return mailflow.refresh_all(ctx)

    @app.post("/api/decisions/{did}/accept")
    def accept_decision(did: int, body: AcceptIn | None = None, user: Principal = Adult):
        return mailflow.accept(ctx, user, did, body.edits if body else None)

    @app.post("/api/decisions/{did}/send")
    def send_decision(did: int, body: SendIn, user: Principal = Adult):
        return mailflow.send_decision(ctx, user, did, body.body, body.confirm)

    @app.post("/api/decisions/{did}/regenerate")
    def regenerate_decision(did: int, body: RegenerateIn | None = None, user: Principal = Adult):
        return mailflow.regenerate(ctx, user, did, body.instructions if body else "")

    @app.post("/api/decisions/{did}/ignore")
    def ignore_decision(did: int, user: Principal = Adult):
        return mailflow.ignore(ctx, user, did)

    @app.get("/api/stats/mail")
    def stats_mail(days: int = Query(7, ge=1, le=90), user: Principal = Adult):
        return mailflow.stats(ctx, days)

    # ------------------------------------------------------------------ factures
    @app.get("/api/bills")
    def get_bills(days: int = Query(60, ge=1, le=730), user: Principal = Child):
        return bills.list_bills(ctx, days)

    @app.post("/api/bills")
    def post_bill(body: BillIn, user: Principal = Adult):
        return bills.add_bill(ctx, body.label, body.amount, body.due, body.recurrence)

    @app.post("/api/bills/{bid}/paid")
    def bill_paid(bid: int, user: Principal = Adult):
        return bills.mark_paid(ctx, bid)

    @app.delete("/api/bills/{bid}")
    def delete_bill(bid: int, user: Principal = Adult):
        bills.delete_bill(ctx, bid)
        return {"deleted": True}

    # ------------------------------------------------------------------ planning pro
    @app.get("/api/pro/pattern")
    def get_pro_pattern(user: Principal = Adult):
        return pro.get_pattern(ctx)

    @app.put("/api/pro/pattern")
    def put_pro_pattern(body: dict, user: Principal = Adult):
        return pro.set_pattern(ctx, body)

    @app.get("/api/pro/exceptions")
    def get_pro_exceptions(member: str | None = None, days: int = Query(60, ge=1, le=730),
                           user: Principal = Adult):
        return pro.list_exceptions(ctx, member, days)

    @app.post("/api/pro/exception")
    def post_pro_exception(body: ProExceptionIn, user: Principal = Adult):
        return pro.set_exception(ctx, body.member, body.date, body.start, body.end, body.label, body.off)

    @app.delete("/api/pro/exception")
    def delete_pro_exception(member: str, date: str, user: Principal = Adult):
        pro.delete_exception(ctx, member, date)
        return {"deleted": True}

    @app.get("/api/conflicts")
    def get_conflicts(days: int = Query(14, ge=1, le=60), user: Principal = Child):
        return pro.conflicts(ctx, days)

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

    # ------------------------------------------------------------------ quotidien enfant
    @app.get("/api/childcare")
    def get_childcare(days: int = Query(7, ge=1, le=60), user: Principal = Child):
        return kids.childcare(ctx, ctx.clock().date(), days)

    @app.get("/api/childcare/pattern")
    def get_pattern(user: Principal = Adult):
        return kids.get_pattern(ctx)

    @app.put("/api/childcare/pattern")
    def put_pattern(body: PatternIn, user: Principal = Adult):
        return kids.set_pattern(ctx, body.child, [d.model_dump() for d in body.days])

    @app.post("/api/childcare/exception")
    def post_exception(body: ExceptionIn, user: Principal = Adult):
        return kids.set_exception(ctx, body.date, body.child, body.drop_by, body.pick_by, body.place, body.note)

    @app.delete("/api/childcare/exception")
    def delete_exception(date: str, child: str, user: Principal = Adult):
        kids.delete_exception(ctx, date, child)
        return {"deleted": True}

    @app.get("/api/routines")
    def get_routines(user: Principal = Child):
        return kids.routines_view(ctx)

    @app.post("/api/routines/{rid}/steps/{sid}/toggle")
    def toggle_routine_step(rid: int, sid: int, user: Principal = Child):
        return kids.toggle_step(ctx, rid, sid)

    @app.put("/api/routines")
    def put_routines(body: list[RoutineIn], user: Principal = Adult):
        return kids.edit_routines(ctx, [r.model_dump() for r in body])

    @app.put("/api/rewards")
    def put_rewards(body: RewardIn, user: Principal = Adult):
        return kids.set_reward(ctx, body.child, body.target, body.label)

    @app.get("/api/chores")
    def get_chores(user: Principal = Child):
        return kids.list_chores(ctx)

    @app.post("/api/chores")
    def post_chore(body: ChoreIn, user: Principal = Adult):
        return kids.add_chore(ctx, body.title, body.every_days, body.weekdays, body.rotation)

    @app.post("/api/chores/{cid}/done")
    def chore_done(cid: int, user: Principal = Child):
        return kids.chore_done(ctx, cid)

    @app.delete("/api/chores/{cid}")
    def delete_chore(cid: int, user: Principal = Adult):
        kids.delete_chore(ctx, cid)
        return {"deleted": True}

    @app.get("/api/messages")
    def get_messages(user: Principal = Child):
        return kids.list_messages(ctx)

    @app.post("/api/messages")
    def post_message(body: MessageIn, user: Principal = Adult):
        return kids.add_message(ctx, user.name, body.text, body.pinned, body.days)

    @app.delete("/api/messages/{mid}")
    def delete_message(mid: int, user: Principal = Adult):
        kids.delete_message(ctx, mid)
        return {"deleted": True}

    # ------------------------------------------------------------------ stocks
    @app.get("/api/stocks")
    def get_stocks(user: Principal = Child):
        return stocks.list_stocks(ctx)

    @app.post("/api/stocks")
    def post_stock(body: StockIn, user: Principal = Adult):
        return stocks.add_stock(ctx, body.name, body.category, body.level, body.auto_add)

    @app.post("/api/stocks/{sid}/level")
    def post_stock_level(sid: int, body: LevelIn, user: Principal = Child):
        return stocks.set_level(ctx, sid, body.level)

    @app.delete("/api/stocks/{sid}")
    def delete_stock(sid: int, user: Principal = Adult):
        stocks.delete_stock(ctx, sid)
        return {"deleted": True}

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
