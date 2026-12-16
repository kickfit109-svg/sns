"""使い方:
    python -m reserve serve [--host 0.0.0.0] [--port 8000]
    python -m reserve remind --when day_before   # 前日のお知らせ（例: 毎日 18:00）
    python -m reserve remind --when morning      # 当日朝のお知らせ（例: 毎日 8:00）
"""
from __future__ import annotations

import argparse
import logging

from .config import Settings, load_store
from .db import Database


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="reserve", description="kickfit109 予約システム")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="予約サイトを起動（お試し用。本番は gunicorn を推奨）")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    r = sub.add_parser("remind", help="お知らせ LINE を送信")
    r.add_argument("--when", choices=["day_before", "morning"], required=True)
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    if args.cmd == "serve":
        from .app import create_app

        create_app().run(host=args.host, port=args.port)
    elif args.cmd == "remind":
        from .reminders import send_reminders

        settings = Settings.from_env()
        n = send_reminders(load_store(), settings, Database(settings.db_path), args.when)
        print(f"{n} 件送信しました" + ("" if settings.line_enabled else "（下書きモード：実際には送っていません）"))


if __name__ == "__main__":
    main()
