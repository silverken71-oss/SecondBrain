"""SQLite storage for Hub-owned data (house, trips, notes, journal)."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import date, timedelta

SCHEMA = """
CREATE TABLE IF NOT EXISTS house_items(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, room TEXT, brand TEXT,
  purchase_date TEXT, warranty_end TEXT, notes TEXT);
CREATE TABLE IF NOT EXISTS maintenance(
  id INTEGER PRIMARY KEY AUTOINCREMENT, item_id INTEGER, title TEXT NOT NULL,
  every_days INTEGER NOT NULL, last_done TEXT, next_due TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS trips(
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, start TEXT, end TEXT,
  destination TEXT, bookings TEXT NOT NULL DEFAULT '[]', checklist TEXT NOT NULL DEFAULT '[]');
CREATE TABLE IF NOT EXISTS notes(
  id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, sensitive INTEGER NOT NULL DEFAULT 0,
  created TEXT NOT NULL, author TEXT);
CREATE TABLE IF NOT EXISTS command_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, user TEXT, intent TEXT, executed INTEGER);
CREATE TABLE IF NOT EXISTS task_owners(task_id TEXT PRIMARY KEY, owner TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sent_alerts(key TEXT PRIMARY KEY, ts TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS care_pattern(
  child TEXT NOT NULL, weekday INTEGER NOT NULL, drop_by TEXT, pick_by TEXT, place TEXT,
  drop_time TEXT, pick_time TEXT, PRIMARY KEY(child, weekday));
CREATE TABLE IF NOT EXISTS care_exception(
  id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, child TEXT NOT NULL, drop_by TEXT,
  pick_by TEXT, place TEXT, note TEXT, UNIQUE(day, child));
CREATE TABLE IF NOT EXISTS routines(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, child TEXT NOT NULL,
  steps TEXT NOT NULL DEFAULT '[]', position INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS routine_done(
  routine_id INTEGER NOT NULL, step_id INTEGER NOT NULL, day TEXT NOT NULL,
  PRIMARY KEY(routine_id, step_id, day));
CREATE TABLE IF NOT EXISTS routine_stars(
  routine_id INTEGER NOT NULL, child TEXT NOT NULL, day TEXT NOT NULL, PRIMARY KEY(routine_id, day));
CREATE TABLE IF NOT EXISTS rewards(
  child TEXT PRIMARY KEY, target INTEGER NOT NULL, label TEXT NOT NULL, base INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS chores(
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, every_days INTEGER,
  weekdays TEXT NOT NULL DEFAULT '[]', rotation TEXT NOT NULL DEFAULT '[]',
  rotation_index INTEGER NOT NULL DEFAULT 0, next_due TEXT NOT NULL, last_done TEXT);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, author TEXT NOT NULL, color TEXT NOT NULL,
  created TEXT NOT NULL, expires TEXT, pinned INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS mail_state(
  account TEXT PRIMARY KEY, uidvalidity INTEGER, last_uid INTEGER, last_run TEXT);
CREATE TABLE IF NOT EXISTS decisions(
  id INTEGER PRIMARY KEY AUTOINCREMENT, account TEXT NOT NULL, owner TEXT, uidvalidity INTEGER,
  uid INTEGER NOT NULL, sender TEXT, subject TEXT, date TEXT, category TEXT NOT NULL, summary TEXT,
  proposal_json TEXT NOT NULL DEFAULT '{}', is_sensitive INTEGER NOT NULL DEFAULT 0, provider TEXT,
  status TEXT NOT NULL DEFAULT 'pending', message_id TEXT, refs TEXT, reply_to TEXT,
  created TEXT NOT NULL, updated TEXT, UNIQUE(account, uidvalidity, uid));
CREATE TABLE IF NOT EXISTS bills(
  id INTEGER PRIMARY KEY AUTOINCREMENT, label TEXT NOT NULL, amount REAL, due TEXT, recurrence TEXT,
  paid INTEGER NOT NULL DEFAULT 0, source TEXT NOT NULL DEFAULT 'manuel', paid_on TEXT);
CREATE TABLE IF NOT EXISTS pro_pattern(
  member TEXT NOT NULL, weekday INTEGER NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL, label TEXT);
CREATE TABLE IF NOT EXISTS pro_exception(
  member TEXT NOT NULL, day TEXT NOT NULL, start_time TEXT, end_time TEXT, label TEXT,
  is_off INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(member, day));
CREATE TABLE IF NOT EXISTS mail_stats(day TEXT NOT NULL, key TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(day, key));
CREATE TABLE IF NOT EXISTS stocks(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT NOT NULL,
  level TEXT NOT NULL DEFAULT 'ok', auto_add INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS mail_audit(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, decision_id INTEGER NOT NULL, account TEXT,
  user TEXT, demo INTEGER NOT NULL DEFAULT 0);
"""

_JSON_COLS = ("bookings", "checklist", "steps", "weekdays", "rotation")


class Database:
    def __init__(self, path: str = ":memory:"):
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    # -- helpers ---------------------------------------------------------
    def _all(self, sql: str, params: tuple = ()) -> list[dict]:
        with self._lock:
            return [self._row(r) for r in self._conn.execute(sql, params).fetchall()]

    def _one(self, sql: str, params: tuple = ()) -> dict | None:
        rows = self._all(sql, params)
        return rows[0] if rows else None

    def _run(self, sql: str, params: tuple = ()) -> int:
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur.lastrowid or 0

    @staticmethod
    def _row(row: sqlite3.Row) -> dict:
        d = dict(row)
        for col in _JSON_COLS:
            if col in d:
                d[col] = json.loads(d[col] or "[]")
        if "sensitive" in d:
            d["sensitive"] = bool(d["sensitive"])
        return d

    # -- generic access for the kids modules (app/kids.py) ----------------
    def query(self, sql: str, params: tuple = ()) -> list[dict]:
        return self._all(sql, params)

    def execute(self, sql: str, params: tuple = ()) -> int:
        return self._run(sql, params)

    # -- house -----------------------------------------------------------
    def add_house_item(self, name, room=None, brand=None, purchase_date=None,
                       warranty_end=None, notes=None) -> dict:
        i = self._run(
            "INSERT INTO house_items(name,room,brand,purchase_date,warranty_end,notes) VALUES(?,?,?,?,?,?)",
            (name, room, brand, purchase_date, warranty_end, notes))
        return self._one("SELECT * FROM house_items WHERE id=?", (i,))

    def list_house_items(self) -> list[dict]:
        return self._all("SELECT * FROM house_items ORDER BY room, name")

    # -- maintenance -----------------------------------------------------
    def add_maintenance(self, title: str, every_days: int, today: date, item_id=None,
                        last_done: str | None = None, next_due: str | None = None) -> dict:
        if not next_due:
            base = date.fromisoformat(last_done) if last_done else today
            next_due = (base + timedelta(days=every_days)).isoformat()
        i = self._run(
            "INSERT INTO maintenance(item_id,title,every_days,last_done,next_due) VALUES(?,?,?,?,?)",
            (item_id, title, every_days, last_done, next_due))
        return self.get_maintenance(i)

    def get_maintenance(self, mid: int) -> dict | None:
        return self._one("SELECT * FROM maintenance WHERE id=?", (mid,))

    def list_maintenance(self) -> list[dict]:
        return self._all("SELECT * FROM maintenance ORDER BY next_due")

    def mark_maintenance_done(self, mid: int, done_on: date) -> dict | None:
        m = self.get_maintenance(mid)
        if not m:
            return None
        nxt = (done_on + timedelta(days=m["every_days"])).isoformat()
        self._run("UPDATE maintenance SET last_done=?, next_due=? WHERE id=?",
                  (done_on.isoformat(), nxt, mid))
        return self.get_maintenance(mid)

    # -- trips -----------------------------------------------------------
    def add_trip(self, title, start=None, end=None, destination=None, bookings=None) -> dict:
        i = self._run(
            "INSERT INTO trips(title,start,end,destination,bookings) VALUES(?,?,?,?,?)",
            (title, start, end, destination, json.dumps(bookings or [], ensure_ascii=False)))
        return self.get_trip(i)

    def get_trip(self, tid: int) -> dict | None:
        return self._one("SELECT * FROM trips WHERE id=?", (tid,))

    def list_trips(self) -> list[dict]:
        return self._all("SELECT * FROM trips ORDER BY start")

    def set_checklist(self, tid: int, checklist: list[dict]) -> dict | None:
        self._run("UPDATE trips SET checklist=? WHERE id=?",
                  (json.dumps(checklist, ensure_ascii=False), tid))
        return self.get_trip(tid)

    # -- notes / journal / owners / alerts ---------------------------------
    def add_note(self, text: str, sensitive: bool, created: str, author: str | None) -> dict:
        i = self._run("INSERT INTO notes(text,sensitive,created,author) VALUES(?,?,?,?)",
                      (text, int(sensitive), created, author))
        return self._one("SELECT * FROM notes WHERE id=?", (i,))

    def list_notes(self) -> list[dict]:
        return self._all("SELECT * FROM notes ORDER BY id DESC")

    def log_command(self, ts: str, user: str | None, intent: str, executed: bool) -> None:
        """Journal of commands: intent only, never the text."""
        self._run("INSERT INTO command_log(ts,user,intent,executed) VALUES(?,?,?,?)",
                  (ts, user, intent, int(executed)))

    def set_task_owner(self, task_id: str, owner: str) -> None:
        self._run("INSERT OR REPLACE INTO task_owners(task_id,owner) VALUES(?,?)", (task_id, owner))

    def task_owner(self, task_id: str) -> str | None:
        r = self._one("SELECT owner FROM task_owners WHERE task_id=?", (task_id,))
        return r["owner"] if r else None

    def alert_sent(self, key: str) -> bool:
        return self._one("SELECT key FROM sent_alerts WHERE key=?", (key,)) is not None

    def mark_alert(self, key: str, ts: str) -> None:
        self._run("INSERT OR IGNORE INTO sent_alerts(key,ts) VALUES(?,?)", (key, ts))
