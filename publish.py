"""書き終えた記事を公開する。使い方：python3 publish.py YYYY-MM-DD-N
date を今の時刻にして feed.xml を作り直し、コミットして push する。"""
import json, re, subprocess, sys
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9)); BR = "vonnector-feed"
aid = sys.argv[1]; path = f"articles/{aid}.json"; now = datetime.now(JST)
def git(*a, check=True):
    p = subprocess.run(["git", *a], capture_output=True, text=True)
    if check and p.returncode: sys.exit(f"NG git {a[0]}: {p.stderr.strip()}")
    return p
if not re.fullmatch(r"\d{4}-\d\d-\d\d-[123]", aid): sys.exit("NG 記事番号")
if aid[:10] != now.strftime("%Y-%m-%d"): sys.exit("NG 今日の記事ではない")
if not "2026-12-31" <= aid[:10] <= "2027-03-31": sys.exit("NG 公開する期間の外")
if git("branch", "--show-current").stdout.strip() != BR: sys.exit("NG ブランチが違う")
git("fetch", "origin", BR)
if git("cat-file", "-e", f"origin/{BR}:{path}", check=False).returncode == 0:
    print("この回の記事はもう公開済み"); sys.exit(0)
git("checkout", "--", "feed.xml"); git("merge", "--ff-only", f"origin/{BR}")
a = json.load(open(path, encoding="utf-8")); a["date"] = now.isoformat(timespec="seconds")
json.dump(a, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
b = subprocess.run([sys.executable, "build_feed.py"], capture_output=True, text=True); print(b.stdout.strip())
if b.returncode: sys.exit(1)
git("add", path, "feed.xml")
git("-c", "user.name=Claude", "-c", "user.email=noreply@anthropic.com", "commit", "-m", f"コラム追加 {aid}")
git("push", "origin", BR); print("公開しました", now.strftime("%H:%M"))
