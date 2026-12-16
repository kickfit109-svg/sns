"""SQLite による保存（予約・お客様・シフト）。"""
from __future__ import annotations

import secrets
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from . import availability
from .config import Menu, Store

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    line_user_id TEXT UNIQUE,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    token TEXT NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    menu_id TEXT NOT NULL,
    menu_name TEXT NOT NULL,
    start TEXT NOT NULL,
    end TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'booked',
    source TEXT NOT NULL DEFAULT 'web',
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    reminded_day_before INTEGER NOT NULL DEFAULT 0,
    reminded_morning INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_bookings_start ON bookings(start);
CREATE TABLE IF NOT EXISTS shifts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    day TEXT NOT NULL,
    staff TEXT NOT NULL,
    start TEXT NOT NULL,
    end TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_shifts_day ON shifts(day);
"""

# 枠を占有するステータス
ACTIVE_STATUSES = ("booked", "confirmed", "visited")
STATUS_LABELS = {
    "booked": "予約済み",
    "confirmed": "来店確認済み",
    "visited": "来店",
    "cancelled": "キャンセル",
    "no_show": "無断キャンセル",
}


class SlotTakenError(Exception):
    """選んだ枠が埋まっていた。"""


def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M")


def _dt(s: str) -> datetime:
    return datetime.fromisoformat(s)


class Database:
    def __init__(self, path: str):
        self.path = path
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._mem = sqlite3.connect(":memory:", check_same_thread=False) if path == ":memory:" else None
        with self.connect() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def connect(self):
        conn = self._mem or sqlite3.connect(self.path, timeout=10, isolation_level=None)
        if self._mem:
            conn.isolation_level = None
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
        finally:
            if not self._mem:
                conn.close()

    # ---------- 読み込み ----------
    def _intervals(self, conn, day: date) -> tuple[list, list]:
        lo, hi = day.isoformat(), (day + timedelta(days=1)).isoformat()
        q = ",".join("?" * len(ACTIVE_STATUSES))
        rows = conn.execute(
            f"SELECT start, end FROM bookings WHERE start >= ? AND start < ? AND status IN ({q})",
            (lo, hi, *ACTIVE_STATUSES),
        ).fetchall()
        bookings = [(_dt(r["start"]), _dt(r["end"])) for r in rows]
        srows = conn.execute("SELECT start, end FROM shifts WHERE day = ?", (day.isoformat(),)).fetchall()
        shifts = [(_dt(r["start"]), _dt(r["end"])) for r in srows]
        return bookings, shifts

    def intervals(self, day: date) -> tuple[list, list]:
        with self.connect() as c:
            return self._intervals(c, day)

    def bookings_on(self, day: date) -> list[sqlite3.Row]:
        lo, hi = day.isoformat(), (day + timedelta(days=1)).isoformat()
        with self.connect() as c:
            return c.execute(
                """SELECT b.*, c.name AS customer_name, c.phone, c.line_user_id
                   FROM bookings b JOIN customers c ON c.id = b.customer_id
                   WHERE b.start >= ? AND b.start < ? ORDER BY b.start, b.id""",
                (lo, hi),
            ).fetchall()

    def booking_by_token(self, token: str):
        with self.connect() as c:
            return c.execute(
                """SELECT b.*, c.name AS customer_name, c.line_user_id
                   FROM bookings b JOIN customers c ON c.id = b.customer_id WHERE b.token = ?""",
                (token,),
            ).fetchone()

    def booking(self, booking_id: int):
        with self.connect() as c:
            return c.execute(
                """SELECT b.*, c.name AS customer_name, c.line_user_id
                   FROM bookings b JOIN customers c ON c.id = b.customer_id WHERE b.id = ?""",
                (booking_id,),
            ).fetchone()

    def upcoming_for_line_user(self, line_user_id: str, now: datetime):
        with self.connect() as c:
            return c.execute(
                """SELECT b.* FROM bookings b JOIN customers c ON c.id = b.customer_id
                   WHERE c.line_user_id = ? AND b.start >= ? AND b.status IN ('booked','confirmed')
                   ORDER BY b.start""",
                (line_user_id, _iso(now)),
            ).fetchall()

    def shifts_on(self, day: date):
        with self.connect() as c:
            return c.execute(
                "SELECT * FROM shifts WHERE day = ? ORDER BY start, staff", (day.isoformat(),)
            ).fetchall()

    # ---------- 書き込み ----------
    def _upsert_customer(self, conn, name: str, phone: str, line_user_id: str | None) -> int:
        now = _iso(datetime.now())
        if line_user_id:
            row = conn.execute("SELECT id FROM customers WHERE line_user_id = ?", (line_user_id,)).fetchone()
            if row:
                conn.execute("UPDATE customers SET name = ?, phone = ? WHERE id = ?", (name, phone, row["id"]))
                return row["id"]
        cur = conn.execute(
            "INSERT INTO customers (name, phone, line_user_id, created_at) VALUES (?, ?, ?, ?)",
            (name, phone, line_user_id or None, now),
        )
        return cur.lastrowid

    def create_booking(
        self,
        store: Store,
        menu: Menu,
        start: datetime,
        name: str,
        phone: str = "",
        line_user_id: str | None = None,
        note: str = "",
        source: str = "web",
    ) -> sqlite3.Row:
        end = start + timedelta(minutes=menu.minutes)
        with self.connect() as c:
            # 同時に同じ枠が押されても二重予約にならないよう、書き込みロックを取ってから再確認する
            c.execute("BEGIN IMMEDIATE")
            try:
                bookings, shifts = self._intervals(c, start.date())
                if not availability.can_book(store, start, menu.minutes, bookings, shifts):
                    raise SlotTakenError()
                cid = self._upsert_customer(c, name, phone, line_user_id)
                token = secrets.token_urlsafe(16)
                c.execute(
                    """INSERT INTO bookings (token, customer_id, menu_id, menu_name, start, end,
                       status, source, note, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                    (token, cid, menu.id, menu.name, _iso(start), _iso(end), "booked", source, note,
                     _iso(datetime.now())),
                )
                c.execute("COMMIT")
            except Exception:
                c.execute("ROLLBACK")
                raise
        return self.booking_by_token(token)

    def set_status(self, booking_id: int, status: str) -> None:
        if status not in STATUS_LABELS:
            raise ValueError(status)
        with self.connect() as c:
            c.execute("UPDATE bookings SET status = ? WHERE id = ?", (status, booking_id))

    def confirm_if_active(self, booking_id: int, line_user_id: str) -> bool:
        """LINE の「行きます」ボタン。本人の有効な予約だけ確認済みにする。"""
        with self.connect() as c:
            cur = c.execute(
                """UPDATE bookings SET status = 'confirmed'
                   WHERE id = ? AND status IN ('booked','confirmed')
                   AND customer_id IN (SELECT id FROM customers WHERE line_user_id = ?)""",
                (booking_id, line_user_id),
            )
            return cur.rowcount > 0

    def add_shift(self, day: date, staff: str, start: datetime, end: datetime) -> None:
        if start >= end:
            raise ValueError("開始は終了より前にしてください")
        with self.connect() as c:
            c.execute(
                "INSERT INTO shifts (day, staff, start, end) VALUES (?, ?, ?, ?)",
                (day.isoformat(), staff, _iso(start), _iso(end)),
            )

    def delete_shift(self, shift_id: int) -> None:
        with self.connect() as c:
            c.execute("DELETE FROM shifts WHERE id = ?", (shift_id,))

    # ---------- リマインド ----------
    def due_reminders(self, day: date, column: str):
        if column not in ("reminded_day_before", "reminded_morning"):
            raise ValueError(column)
        lo, hi = day.isoformat(), (day + timedelta(days=1)).isoformat()
        with self.connect() as c:
            return c.execute(
                f"""SELECT b.*, c.name AS customer_name, c.line_user_id
                    FROM bookings b JOIN customers c ON c.id = b.customer_id
                    WHERE b.start >= ? AND b.start < ? AND b.status IN ('booked','confirmed')
                    AND c.line_user_id IS NOT NULL AND b.{column} = 0 ORDER BY b.start""",
                (lo, hi),
            ).fetchall()

    def mark_reminded(self, booking_id: int, column: str) -> None:
        if column not in ("reminded_day_before", "reminded_morning"):
            raise ValueError(column)
        with self.connect() as c:
            c.execute(f"UPDATE bookings SET {column} = 1 WHERE id = ?", (booking_id,))
