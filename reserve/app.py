"""Flask アプリ本体（お客様の予約画面・管理画面・LINE Webhook）。"""
from __future__ import annotations

import hmac
import json
import logging
import secrets
from datetime import date, datetime, timedelta
from functools import wraps
from urllib.parse import parse_qs

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

from . import availability, line
from .config import Settings, Store, load_store
from .db import STATUS_LABELS, Database, SlotTakenError

log = logging.getLogger(__name__)


def create_app(store: Store | None = None, settings: Settings | None = None) -> Flask:
    store = store or load_store()
    settings = settings or Settings.from_env()
    app = Flask(__name__)
    if not settings.secret_key:
        log.warning("RESERVE_SECRET_KEY が未設定です。再起動するとログインが切れます。")
    app.secret_key = settings.secret_key or secrets.token_hex(32)
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=settings.base_url.startswith("https://"),
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
    )
    db = Database(settings.db_path)
    client = line.LineClient(settings)
    app.extensions["reserve"] = {"store": store, "settings": settings, "db": db, "line": client}

    def now() -> datetime:
        fixed = app.config.get("NOW")  # テスト用
        return fixed or datetime.now(store.tz).replace(tzinfo=None, second=0, microsecond=0)

    # ---------- 共通 ----------
    def csrf_token() -> str:
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(24)
        return session["csrf"]

    @app.before_request
    def check_csrf():
        if request.method == "POST" and request.endpoint != "line_webhook":
            sent = request.form.get("csrf", "")
            if not sent or not hmac.compare_digest(sent, session.get("csrf", "")):
                abort(400, "画面が古くなっています。戻って再読み込みしてください。")

    @app.context_processor
    def inject():
        return {
            "store": store,
            "settings": settings,
            "csrf_token": csrf_token,
            "fmt_dt": line.fmt_dt,
            "status_labels": STATUS_LABELS,
            "weekdays": line.WEEKDAYS,
        }

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        return resp

    # ---------- お客様向け ----------
    @app.get("/")
    def index():
        return render_template("index.html", menus=store.menus)

    @app.get("/book/<menu_id>")
    def choose_time(menu_id):
        menu = store.menu(menu_id) or abort(404)
        today = now().date()
        days = [today + timedelta(days=i) for i in range(store.booking_days_ahead + 1)]
        try:
            day = date.fromisoformat(request.args.get("date", "")) if request.args.get("date") else None
        except ValueError:
            day = None
        if day is None or day not in days:
            # 最初に空きがある日を選んでおく
            day = next((d for d in days if _starts(d, menu.minutes)), today)
        starts = _starts(day, menu.minutes)
        return render_template("choose_time.html", menu=menu, days=days, day=day, starts=starts)

    def _starts(day: date, minutes: int) -> list[datetime]:
        bookings, shifts = db.intervals(day)
        return availability.available_starts(store, day, minutes, bookings, shifts, now())

    @app.route("/book/<menu_id>/form", methods=["GET", "POST"])
    def booking_form(menu_id):
        menu = store.menu(menu_id) or abort(404)
        src = request.form if request.method == "POST" else request.args
        try:
            start = datetime.fromisoformat(src.get("start", ""))
        except ValueError:
            abort(400)
        if request.method == "GET":
            return render_template("form.html", menu=menu, start=start, form={})

        form = {k: request.form.get(k, "").strip() for k in ("name", "phone", "note")}
        errors = []
        if not form["name"]:
            errors.append("お名前を入力してください")
        if len(form["name"]) > 50 or len(form["phone"]) > 20 or len(form["note"]) > 500:
            errors.append("入力が長すぎます")
        if start < now() + timedelta(minutes=store.min_lead_minutes):
            errors.append("その時間はもう予約できません")
        if errors:
            for e in errors:
                flash(e)
            return render_template("form.html", menu=menu, start=start, form=form), 400

        line_user_id = None
        id_token = request.form.get("id_token", "")
        if id_token:
            line_user_id = line.verify_id_token(id_token, settings.line_login_channel_id)
        try:
            b = db.create_booking(store, menu, start, form["name"], form["phone"], line_user_id,
                                  form["note"], source="line" if line_user_id else "web")
        except SlotTakenError:
            flash("タッチの差でその枠が埋まりました。別の時間をお選びください。")
            return redirect(url_for("choose_time", menu_id=menu.id, date=start.date().isoformat()))
        if line_user_id:
            client.push(line_user_id, line.booked_message(store, settings, b))
        return redirect(url_for("booking_detail", token=b["token"], new=1))

    @app.get("/b/<token>")
    def booking_detail(token):
        b = db.booking_by_token(token) or abort(404)
        return render_template("detail.html", b=b, can_cancel=_can_cancel(b), new=request.args.get("new"))

    def _can_cancel(b) -> bool:
        if b["status"] not in ("booked", "confirmed"):
            return False
        deadline = datetime.fromisoformat(b["start"]) - timedelta(minutes=store.cancel_deadline_minutes)
        return now() <= deadline

    @app.post("/b/<token>/cancel")
    def cancel_booking(token):
        b = db.booking_by_token(token) or abort(404)
        if not _can_cancel(b):
            flash("この予約はこちらからキャンセルできません。お店にご連絡ください。")
        else:
            db.set_status(b["id"], "cancelled")
            flash("キャンセルしました。")
            if b["line_user_id"]:
                client.push(b["line_user_id"], [line.text(
                    f"【{store.name}】{line.fmt_dt(b['start'])} のご予約をキャンセルしました。")])
        return redirect(url_for("booking_detail", token=token))

    # ---------- LINE Webhook ----------
    @app.post("/line/webhook")
    def line_webhook():
        body = request.get_data()
        if not line.verify_signature(settings.line_channel_secret, body,
                                     request.headers.get("X-Line-Signature", "")):
            abort(400)
        for ev in json.loads(body or b"{}").get("events", []):
            try:
                _handle_event(ev)
            except Exception:
                log.exception("LINE イベント処理に失敗: %s", ev.get("type"))
        return "OK"

    def _handle_event(ev: dict) -> None:
        user_id = (ev.get("source") or {}).get("userId")
        token = ev.get("replyToken")
        url = line.booking_url(settings)
        if ev.get("type") == "follow" and token:
            client.reply(token, [line.text(
                f"友だち追加ありがとうございます！\n{store.name}のご予約は24時間こちらから\n{url}")])
        elif ev.get("type") == "postback" and user_id:
            data = parse_qs((ev.get("postback") or {}).get("data", ""))
            if data.get("action") == ["confirm"] and data.get("id", [""])[0].isdigit():
                ok = db.confirm_if_active(int(data["id"][0]), user_id)
                msg = "ありがとうございます。お待ちしております！" if ok else "ご予約が見つかりませんでした。"
                if token:
                    client.reply(token, [line.text(msg)])
        elif ev.get("type") == "message" and token and user_id:
            t = ((ev.get("message") or {}).get("text") or "")
            if "予約" in t:
                rows = db.upcoming_for_line_user(user_id, now())
                lines = [f"・{line.fmt_dt(r['start'])} {r['menu_name']}" for r in rows]
                head = "ご予約中:\n" + "\n".join(lines) + "\n\n" if lines else ""
                client.reply(token, [line.text(f"{head}ご予約はこちらから\n{url}")])

    # ---------- 管理画面 ----------
    def admin_required(f):
        @wraps(f)
        def wrapper(*a, **kw):
            if not session.get("admin"):
                return redirect(url_for("admin_login", next=request.path))
            return f(*a, **kw)
        return wrapper

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if not settings.admin_password:
            return render_template("admin/login.html", disabled=True), 503
        if request.method == "POST":
            if hmac.compare_digest(request.form.get("password", ""), settings.admin_password):
                session.clear()
                session["admin"] = True
                session.permanent = True
                nxt = request.args.get("next", "")
                return redirect(nxt if nxt.startswith("/admin") else url_for("admin_day"))
            flash("パスワードが違います")
        return render_template("admin/login.html", disabled=False)

    @app.post("/admin/logout")
    def admin_logout():
        session.clear()
        return redirect(url_for("admin_login"))

    def _day_arg() -> date:
        try:
            return date.fromisoformat(request.values.get("date", ""))
        except ValueError:
            return now().date()

    @app.get("/admin")
    @admin_required
    def admin_day():
        day = _day_arg()
        bookings, shifts = db.intervals(day)
        rows = availability.slot_table(store, day, bookings, shifts)
        return render_template(
            "admin/day.html", day=day, bookings=db.bookings_on(day), rows=rows,
            shifts=db.shifts_on(day), closed=availability.is_closed_day(store, day),
            prev=day - timedelta(days=1), next=day + timedelta(days=1), menus=store.menus,
        )

    @app.post("/admin/bookings/<int:booking_id>/status")
    @admin_required
    def admin_set_status(booking_id):
        b = db.booking(booking_id) or abort(404)
        status = request.form.get("status", "")
        if status not in STATUS_LABELS:
            abort(400)
        db.set_status(booking_id, status)
        return redirect(url_for("admin_day", date=b["start"][:10]))

    @app.post("/admin/bookings")
    @admin_required
    def admin_add_booking():
        day = _day_arg()
        menu = store.menu(request.form.get("menu_id", "")) or abort(400)
        name = request.form.get("name", "").strip()
        try:
            start = datetime.combine(day, datetime.strptime(request.form.get("time", ""), "%H:%M").time())
        except ValueError:
            flash("時間の形式が正しくありません")
            return redirect(url_for("admin_day", date=day.isoformat()))
        if not name:
            flash("お名前を入力してください")
        else:
            try:
                db.create_booking(store, menu, start, name, request.form.get("phone", "").strip(),
                                  note=request.form.get("note", "").strip(), source="admin")
                flash(f"{start:%H:%M} {name}様 の予約を入れました")
            except SlotTakenError:
                flash("その時間は枠が空いていません（出勤人数・営業時間・15分単位を確認してください）")
        return redirect(url_for("admin_day", date=day.isoformat()))

    @app.post("/admin/shifts")
    @admin_required
    def admin_add_shift():
        day = _day_arg()
        staff = request.form.get("staff", "").strip()
        try:
            s = datetime.combine(day, datetime.strptime(request.form["start"], "%H:%M").time())
            e = datetime.combine(day, datetime.strptime(request.form["end"], "%H:%M").time())
            if not staff:
                raise ValueError("スタッフ名を入力してください")
            db.add_shift(day, staff, s, e)
        except (KeyError, ValueError) as ex:
            flash(f"シフトを追加できませんでした: {ex}")
        return redirect(url_for("admin_day", date=day.isoformat()))

    @app.post("/admin/shifts/<int:shift_id>/delete")
    @admin_required
    def admin_delete_shift(shift_id):
        db.delete_shift(shift_id)
        return redirect(url_for("admin_day", date=_day_arg().isoformat()))

    @app.get("/healthz")
    def healthz():
        return "ok"

    return app
