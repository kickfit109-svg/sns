"""店舗設定（store.json）と環境変数の読み込み。"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # dotenv 未インストールでも動く
    pass

PKG_DIR = Path(__file__).resolve().parent
ROOT = PKG_DIR.parent
DEFAULT_STORE_PATH = ROOT / "data" / "store.json"
EXAMPLE_STORE_PATH = PKG_DIR / "store.example.json"
DEFAULT_DB_PATH = ROOT / "data" / "reserve.sqlite3"


def _parse_hm(value: str) -> time:
    h, m = value.split(":")
    return time(int(h), int(m))


@dataclass(frozen=True)
class Menu:
    id: str
    name: str
    minutes: int
    price: int = 0
    description: str = ""


@dataclass(frozen=True)
class Store:
    name: str
    timezone: str
    slot_minutes: int
    open: time
    close: time
    closed_weekdays: tuple[int, ...]  # 0=月 ... 6=日
    closed_dates: tuple[str, ...]  # "YYYY-MM-DD"
    booking_days_ahead: int
    min_lead_minutes: int
    cancel_deadline_minutes: int
    default_staff: int
    menus: tuple[Menu, ...] = field(default_factory=tuple)

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    def menu(self, menu_id: str) -> Menu | None:
        return next((m for m in self.menus if m.id == menu_id), None)

    @classmethod
    def from_dict(cls, d: dict) -> "Store":
        slot = int(d.get("slot_minutes", 15))
        menus = tuple(Menu(**m) for m in d.get("menus", []))
        for m in menus:
            if m.minutes <= 0 or m.minutes % slot:
                raise ValueError(
                    f"メニュー『{m.name}』の時間 {m.minutes}分 は {slot}分単位にしてください"
                )
        store = cls(
            name=d.get("name", "店舗"),
            timezone=d.get("timezone", "Asia/Tokyo"),
            slot_minutes=slot,
            open=_parse_hm(d.get("open", "10:00")),
            close=_parse_hm(d.get("close", "20:00")),
            closed_weekdays=tuple(d.get("closed_weekdays", [])),
            closed_dates=tuple(d.get("closed_dates", [])),
            booking_days_ahead=int(d.get("booking_days_ahead", 30)),
            min_lead_minutes=int(d.get("min_lead_minutes", 60)),
            cancel_deadline_minutes=int(d.get("cancel_deadline_minutes", 180)),
            default_staff=int(d.get("default_staff", 1)),
            menus=menus,
        )
        if store.open >= store.close:
            raise ValueError("open は close より前の時刻にしてください")
        return store


def load_store(path: str | Path | None = None) -> Store:
    p = Path(path or os.environ.get("RESERVE_STORE") or DEFAULT_STORE_PATH)
    if not p.exists():
        p = EXAMPLE_STORE_PATH
    with open(p, encoding="utf-8") as f:
        return Store.from_dict(json.load(f))


@dataclass(frozen=True)
class Settings:
    db_path: str
    secret_key: str
    admin_password: str
    base_url: str
    line_channel_secret: str
    line_channel_access_token: str
    line_login_channel_id: str  # LIFF を置く LINE ログインチャネルの ID
    liff_id: str

    @property
    def line_enabled(self) -> bool:
        return bool(self.line_channel_access_token)

    @classmethod
    def from_env(cls) -> "Settings":
        e = os.environ.get
        return cls(
            db_path=e("RESERVE_DB", str(DEFAULT_DB_PATH)),
            secret_key=e("RESERVE_SECRET_KEY", ""),
            admin_password=e("RESERVE_ADMIN_PASSWORD", ""),
            base_url=e("RESERVE_BASE_URL", "http://localhost:8000").rstrip("/"),
            line_channel_secret=e("LINE_CHANNEL_SECRET", ""),
            line_channel_access_token=e("LINE_CHANNEL_ACCESS_TOKEN", ""),
            line_login_channel_id=e("LINE_LOGIN_CHANNEL_ID", ""),
            liff_id=e("LIFF_ID", ""),
        )
