"""LINE Messaging API / LIFF とのやり取り。

トークン未設定のときは送信せず、内容をログに出すだけ（下書きモード）。
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
from datetime import datetime

import requests

from .config import Settings, Store

log = logging.getLogger(__name__)
API = "https://api.line.me/v2/bot"
WEEKDAYS = "月火水木金土日"


def fmt_dt(start: str | datetime) -> str:
    dt = datetime.fromisoformat(start) if isinstance(start, str) else start
    return f"{dt.month}/{dt.day}({WEEKDAYS[dt.weekday()]}) {dt:%H:%M}"


def verify_signature(channel_secret: str, body: bytes, signature: str) -> bool:
    if not channel_secret or not signature:
        return False
    mac = hmac.new(channel_secret.encode(), body, hashlib.sha256).digest()
    return hmac.compare_digest(base64.b64encode(mac).decode(), signature)


def verify_id_token(id_token: str, channel_id: str) -> str | None:
    """LIFF の IDトークンを LINE に確認し、本物なら LINE のユーザーIDを返す。"""
    if not id_token or not channel_id:
        return None
    try:
        r = requests.post(
            "https://api.line.me/oauth2/v2.1/verify",
            data={"id_token": id_token, "client_id": channel_id},
            timeout=10,
        )
    except requests.RequestException:
        log.exception("IDトークンの確認に失敗")
        return None
    if r.status_code != 200:
        log.warning("IDトークンが無効: %s", r.text[:200])
        return None
    return r.json().get("sub")


class LineClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    def _post(self, path: str, payload: dict) -> bool:
        if not self.settings.line_enabled:
            log.info("[LINE 下書きモード] %s %s", path, payload)
            return True
        try:
            r = requests.post(
                f"{API}{path}",
                json=payload,
                headers={"Authorization": f"Bearer {self.settings.line_channel_access_token}"},
                timeout=10,
            )
        except requests.RequestException:
            log.exception("LINE 送信に失敗")
            return False
        if r.status_code != 200:
            log.error("LINE 送信エラー %s: %s", r.status_code, r.text[:300])
            return False
        return True

    def push(self, to: str, messages: list[dict]) -> bool:
        return self._post("/message/push", {"to": to, "messages": messages})

    def reply(self, reply_token: str, messages: list[dict]) -> bool:
        return self._post("/message/reply", {"replyToken": reply_token, "messages": messages})


# ---------- メッセージの文面 ----------
def text(t: str) -> dict:
    return {"type": "text", "text": t}


def booking_url(settings: Settings) -> str:
    return f"https://liff.line.me/{settings.liff_id}" if settings.liff_id else f"{settings.base_url}/"


def booked_message(store: Store, settings: Settings, b) -> list[dict]:
    return [text(
        f"【{store.name}】ご予約ありがとうございます。\n\n"
        f"日時：{fmt_dt(b['start'])}\nメニュー：{b['menu_name']}\n\n"
        f"変更・キャンセルはこちら\n{settings.base_url}/b/{b['token']}"
    )]


def reminder_message(store: Store, settings: Settings, b, when: str) -> list[dict]:
    head = "明日のご予約のお知らせです。" if when == "day_before" else "本日のご予約のお知らせです。"
    body = f"{head}\n{fmt_dt(b['start'])}\n{b['menu_name']}"
    return [{
        "type": "template",
        "altText": f"【{store.name}】{head} {fmt_dt(b['start'])}",
        "template": {
            "type": "buttons",
            "title": store.name[:40],
            "text": body[:160],
            "actions": [
                {"type": "postback", "label": "行きます", "data": f"action=confirm&id={b['id']}",
                 "displayText": "行きます"},
                {"type": "uri", "label": "変更・キャンセル", "uri": f"{settings.base_url}/b/{b['token']}"},
            ],
        },
    }]
