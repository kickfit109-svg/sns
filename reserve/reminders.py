"""前日・当日朝のお知らせ LINE を送る（cron などで定期実行）。"""
from __future__ import annotations

from datetime import datetime, timedelta

from . import line
from .config import Settings, Store
from .db import Database

COLUMNS = {"day_before": "reminded_day_before", "morning": "reminded_morning"}


def send_reminders(store: Store, settings: Settings, db: Database, when: str,
                   now: datetime | None = None, client: line.LineClient | None = None) -> int:
    if when not in COLUMNS:
        raise ValueError(when)
    now = now or datetime.now(store.tz).replace(tzinfo=None)
    target = now.date() + (timedelta(days=1) if when == "day_before" else timedelta())
    client = client or line.LineClient(settings)
    sent = 0
    for b in db.due_reminders(target, COLUMNS[when]):
        if when == "morning" and datetime.fromisoformat(b["start"]) <= now:
            continue
        if client.push(b["line_user_id"], line.reminder_message(store, settings, b, when)):
            db.mark_reminded(b["id"], COLUMNS[when])
            sent += 1
    return sent
