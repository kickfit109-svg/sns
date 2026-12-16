"""空き枠の計算（DBに依存しない純粋なロジック）。

考え方:
- 1日を slot_minutes（既定15分）ごとのコマに分ける。
- 各コマの「受けられる人数」= そのコマに出勤しているスタッフの人数。
  その日のシフトが1件も登録されていなければ、営業時間中は default_staff 人。
- メニューの時間ぶん連続するすべてのコマで「予約数 < 受けられる人数」なら予約できる。
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from .config import Store

Interval = tuple[datetime, datetime]


def day_bounds(store: Store, day: date) -> Interval:
    return datetime.combine(day, store.open), datetime.combine(day, store.close)


def is_closed_day(store: Store, day: date) -> bool:
    return day.weekday() in store.closed_weekdays or day.isoformat() in store.closed_dates


def _overlap_count(intervals: list[Interval], start: datetime, end: datetime) -> int:
    return sum(1 for s, e in intervals if s < end and start < e)


def capacity_at(store: Store, day: date, shifts: list[Interval], slot_start: datetime) -> int:
    open_dt, close_dt = day_bounds(store, day)
    if not (open_dt <= slot_start < close_dt):
        return 0
    slot_end = slot_start + timedelta(minutes=store.slot_minutes)
    if not shifts:
        return store.default_staff
    # スタッフはコマ全体をカバーしているときだけ数える
    return sum(1 for s, e in shifts if s <= slot_start and slot_end <= e)


def can_book(
    store: Store,
    start: datetime,
    minutes: int,
    bookings: list[Interval],
    shifts: list[Interval],
) -> bool:
    day = start.date()
    if is_closed_day(store, day):
        return False
    open_dt, close_dt = day_bounds(store, day)
    end = start + timedelta(minutes=minutes)
    if start < open_dt or end > close_dt:
        return False
    if (start - open_dt) % timedelta(minutes=store.slot_minutes):
        return False
    step = timedelta(minutes=store.slot_minutes)
    t = start
    while t < end:
        cap = capacity_at(store, day, shifts, t)
        if _overlap_count(bookings, t, t + step) >= cap:
            return False
        t += step
    return True


def available_starts(
    store: Store,
    day: date,
    minutes: int,
    bookings: list[Interval],
    shifts: list[Interval],
    now: datetime,
) -> list[datetime]:
    """予約できる開始時刻の一覧。now はお店のタイムゾーンの naive datetime。"""
    if is_closed_day(store, day):
        return []
    if day > now.date() + timedelta(days=store.booking_days_ahead):
        return []
    earliest = now + timedelta(minutes=store.min_lead_minutes)
    open_dt, close_dt = day_bounds(store, day)
    step = timedelta(minutes=store.slot_minutes)
    out: list[datetime] = []
    t = open_dt
    while t + timedelta(minutes=minutes) <= close_dt:
        if t >= earliest and can_book(store, t, minutes, bookings, shifts):
            out.append(t)
        t += step
    return out


def slot_table(
    store: Store, day: date, bookings: list[Interval], shifts: list[Interval]
) -> list[tuple[datetime, int, int]]:
    """管理画面用: (コマ開始, 予約数, 受けられる人数) の一覧。"""
    open_dt, close_dt = day_bounds(store, day)
    step = timedelta(minutes=store.slot_minutes)
    rows = []
    t = open_dt
    while t < close_dt:
        rows.append((t, _overlap_count(bookings, t, t + step), capacity_at(store, day, shifts, t)))
        t += step
    return rows
