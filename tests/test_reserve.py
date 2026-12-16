import base64
import hashlib
import hmac
import json
import re
from datetime import date, datetime

import pytest

from reserve import availability, line
from reserve.app import create_app
from reserve.config import Settings, Store
from reserve.db import Database, SlotTakenError
from reserve.reminders import send_reminders

STORE = Store.from_dict({
    "name": "テスト店", "slot_minutes": 15, "open": "10:00", "close": "12:00",
    "closed_weekdays": [1], "booking_days_ahead": 14, "min_lead_minutes": 60,
    "cancel_deadline_minutes": 180, "default_staff": 1,
    "menus": [{"id": "a", "name": "45分", "minutes": 45}, {"id": "b", "name": "30分", "minutes": 30}],
})
DAY = date(2026, 12, 21)  # 月曜
NOW = datetime(2026, 12, 20, 9, 0)


def dt(h, m=0, d=DAY):
    return datetime.combine(d, datetime.min.time()).replace(hour=h, minute=m)


def settings(tmp_path, **kw):
    base = dict(db_path=str(tmp_path / "t.sqlite3"), secret_key="s", admin_password="pw",
                base_url="https://example.test", line_channel_secret="sec",
                line_channel_access_token="", line_login_channel_id="", liff_id="")
    base.update(kw)
    return Settings(**base)


# ---------- 空き枠 ----------
def test_menu_must_fit_slot_unit():
    with pytest.raises(ValueError):
        Store.from_dict({"slot_minutes": 15, "menus": [{"id": "x", "name": "x", "minutes": 40}]})


def test_15min_starts_and_closing_time():
    starts = availability.available_starts(STORE, DAY, 45, [], [], NOW)
    assert starts[0] == dt(10, 0) and starts[1] == dt(10, 15)
    assert starts[-1] == dt(11, 15)  # 11:15 + 45分 = 12:00 閉店


def test_booking_blocks_overlapping_slots_only():
    bookings = [(dt(10, 30), dt(11, 0))]
    starts = availability.available_starts(STORE, DAY, 30, bookings, [], NOW)
    assert dt(10, 0) in starts          # 10:00-10:30 は重ならない
    assert dt(10, 15) not in starts
    assert dt(10, 45) not in starts
    assert dt(11, 0) in starts


def test_capacity_follows_shifts():
    shifts = [(dt(10), dt(12)), (dt(10), dt(11))]  # 10-11時は2人、11-12時は1人
    bookings = [(dt(10), dt(10, 30)), (dt(11), dt(11, 30))]
    assert availability.can_book(STORE, dt(10), 30, bookings, shifts)       # 2人目が受けられる
    assert not availability.can_book(STORE, dt(11), 30, bookings, shifts)   # 1人なので満席
    assert not availability.can_book(STORE, dt(10, 45), 30, bookings + [(dt(10), dt(10, 30))], shifts)


def test_closed_day_lead_time_and_horizon():
    tuesday = date(2026, 12, 22)
    assert availability.available_starts(STORE, tuesday, 30, [], [], NOW) == []
    same_day = availability.available_starts(STORE, DAY, 30, [], [], dt(10, 10))
    assert same_day[0] == dt(11, 15)  # 1時間後以降
    assert availability.available_starts(STORE, date(2027, 1, 30), 30, [], [], NOW) == []


# ---------- DB ----------
def test_double_booking_is_rejected(tmp_path):
    db = Database(str(tmp_path / "d.sqlite3"))
    menu = STORE.menu("a")
    db.create_booking(STORE, menu, dt(10), "山田")
    with pytest.raises(SlotTakenError):
        db.create_booking(STORE, menu, dt(10, 30), "佐藤")
    b = db.create_booking(STORE, menu, dt(10, 45), "佐藤")
    db.set_status(b["id"], "cancelled")
    db.create_booking(STORE, menu, dt(10, 45), "鈴木")  # キャンセル枠は再び取れる


def test_line_customer_is_reused(tmp_path):
    db = Database(str(tmp_path / "d.sqlite3"))
    b1 = db.create_booking(STORE, STORE.menu("b"), dt(10), "山田", line_user_id="U1")
    b2 = db.create_booking(STORE, STORE.menu("b"), dt(11), "山田太郎", line_user_id="U1")
    assert b1["customer_id"] == b2["customer_id"]
    assert not db.confirm_if_active(b1["id"], "U-other")
    assert db.confirm_if_active(b1["id"], "U1")
    assert db.booking(b1["id"])["status"] == "confirmed"


# ---------- 画面 ----------
@pytest.fixture
def client(tmp_path):
    app = create_app(STORE, settings(tmp_path))
    app.config.update(TESTING=True, NOW=NOW)
    return app.test_client()


def csrf(c, path):
    html = c.get(path).get_data(as_text=True)
    return re.search(r'name="csrf" value="([^"]+)"', html).group(1)


def test_customer_booking_flow(client):
    assert "45分" in client.get("/").get_data(as_text=True)
    html = client.get("/book/a?date=2026-12-21").get_data(as_text=True)
    assert "10:15" in html
    path = "/book/a/form?start=2026-12-21T10:00"
    token = csrf(client, path)
    r = client.post("/book/a/form", data={"csrf": token, "start": "2026-12-21T10:00", "name": "山田"})
    assert r.status_code == 302 and "/b/" in r.location
    detail = client.get(r.location).get_data(as_text=True)
    assert "山田 様" in detail and "キャンセル" in detail
    # 同じ枠はもう出ない
    assert ">10:00<" not in client.get("/book/a?date=2026-12-21").get_data(as_text=True)
    # 同じ枠に再度 POST するとはじかれる
    r2 = client.post("/book/a/form", data={"csrf": token, "start": "2026-12-21T10:00", "name": "佐藤"})
    assert r2.status_code == 302 and "/book/a?" in r2.location
    # キャンセル
    booking_path = r.location.split("?")[0]
    r3 = client.post(booking_path + "/cancel", data={"csrf": token})
    assert "キャンセル" in client.get(r3.location).get_data(as_text=True)


def test_post_without_csrf_is_rejected(client):
    r = client.post("/book/a/form", data={"start": "2026-12-21T10:00", "name": "x"})
    assert r.status_code == 400


def test_admin_requires_login_and_can_add(client):
    assert client.get("/admin").status_code == 302
    t = csrf(client, "/admin/login")
    assert client.post("/admin/login", data={"csrf": t, "password": "bad"}).status_code == 200
    client.post("/admin/login", data={"csrf": t, "password": "pw"})
    t = csrf(client, "/admin?date=2026-12-21")
    client.post("/admin/shifts", data={"csrf": t, "date": "2026-12-21", "staff": "A", "start": "10:00", "end": "12:00"})
    client.post("/admin/shifts", data={"csrf": t, "date": "2026-12-21", "staff": "B", "start": "10:00", "end": "12:00"})
    for name in ("店頭1", "店頭2"):
        client.post("/admin/bookings", data={"csrf": t, "date": "2026-12-21", "time": "10:00",
                                             "menu_id": "b", "name": name})
    html = client.get("/admin?date=2026-12-21").get_data(as_text=True)
    assert "店頭1" in html and "店頭2" in html and "2/2" in html


def _sign(body: bytes) -> str:
    return base64.b64encode(hmac.new(b"sec", body, hashlib.sha256).digest()).decode()


def test_webhook_signature_and_confirm(tmp_path):
    s = settings(tmp_path)
    app = create_app(STORE, s)
    app.config.update(TESTING=True, NOW=NOW)
    db = app.extensions["reserve"]["db"]
    b = db.create_booking(STORE, STORE.menu("b"), dt(10), "山田", line_user_id="U1")
    c = app.test_client()
    body = json.dumps({"events": [{"type": "postback", "replyToken": "r", "source": {"userId": "U1"},
                                   "postback": {"data": f"action=confirm&id={b['id']}"}}]}).encode()
    assert c.post("/line/webhook", data=body, headers={"X-Line-Signature": "bad"}).status_code == 400
    assert c.post("/line/webhook", data=body, headers={"X-Line-Signature": _sign(body)}).status_code == 200
    assert db.booking(b["id"])["status"] == "confirmed"


class FakeLine:
    def __init__(self):
        self.sent = []

    def push(self, to, messages):
        self.sent.append((to, messages))
        return True


def test_reminders_sent_once(tmp_path):
    s = settings(tmp_path)
    db = Database(s.db_path)
    db.create_booking(STORE, STORE.menu("b"), dt(10), "山田", line_user_id="U1")
    db.create_booking(STORE, STORE.menu("b"), dt(11), "電話の人")  # LINE なし → 送らない
    fake = FakeLine()
    assert send_reminders(STORE, s, db, "day_before", now=NOW, client=fake) == 1
    assert send_reminders(STORE, s, db, "day_before", now=NOW, client=fake) == 0
    assert fake.sent[0][0] == "U1"
    assert fake.sent[0][1][0]["template"]["actions"][0]["label"] == "行きます"
    assert line.fmt_dt("2026-12-21T10:00") == "12/21(月) 10:00"
