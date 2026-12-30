"""書き終えた記事を公開する。使い方：python3 publish.py YYYY-MM-DD-N
date を今の時刻（朝の回を6時前に載せるときは6:00〜6:03）にして feed.xml を作り直し、コミットして push する。
予備を使うとき：python3 publish.py YYYY-MM-DD-N --from reserve/xxx.json（使った予備は消える）
予備を足したとき：python3 publish.py --stock（予備だけを push する。公開はされない）"""
import json, os, re, subprocess, sys
from datetime import datetime, timedelta, timezone
from publish_time import stamp

JST = timezone(timedelta(hours=9)); BR = "vonnector-feed"
aid = sys.argv[1]; path = f"articles/{aid}.json"; now = datetime.now(JST)
ID = ["-c", "user.name=Claude", "-c", "user.email=noreply@anthropic.com"]
def git(*a, check=True):
    p = subprocess.run(["git", *a], capture_output=True, text=True)
    if check and p.returncode: sys.exit(f"NG git {a[0]}: {p.stderr.strip()}")
    return p
if aid == "--stock":
    b = subprocess.run([sys.executable, "build_feed.py", "--reserve"], capture_output=True, text=True); print(b.stdout.strip())
    if b.returncode: sys.exit(1)
    if git("branch", "--show-current").stdout.strip() != BR: sys.exit("NG ブランチが違う")
    git("fetch", "origin", BR); git("merge", "--ff-only", f"origin/{BR}"); git("add", "-A", "reserve")
    git(*ID, "commit", "-m", "予備の記事を更新", "--", "reserve"); git("push", "origin", BR); print("予備を保存しました"); sys.exit(0)
src = sys.argv[3] if sys.argv[2:3] == ["--from"] else None
if not re.fullmatch(r"\d{4}-\d\d-\d\d-[1-4]", aid): sys.exit("NG 記事番号")
if aid[:10] != now.strftime("%Y-%m-%d"): sys.exit("NG 今日の記事ではない")
if not ("2026-12-29" if aid.endswith(("-3", "-4")) else "2026-12-30") <= aid[:10] <= "2027-03-31": sys.exit("NG 公開する期間の外")
if git("branch", "--show-current").stdout.strip() != BR: sys.exit("NG ブランチが違う")
git("fetch", "origin", BR)
if git("cat-file", "-e", f"origin/{BR}:{path}", check=False).returncode == 0:
    print("この回の記事はもう公開済み"); sys.exit(0)
git("checkout", "--", "feed.xml"); git("merge", "--ff-only", f"origin/{BR}")
if src and (not re.fullmatch(r"reserve/(column|series)-\d\d\d\.json", src) or ("series" in src) != aid.endswith(("-3", "-4"))):
    sys.exit("NG 予備の種類が回と合わない")
a = json.load(open(src or path, encoding="utf-8")); a["date"] = stamp(aid, now).isoformat(timespec="seconds")
json.dump(a, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
b = subprocess.run([sys.executable, "build_feed.py"], capture_output=True, text=True); print(b.stdout.strip())
if b.returncode:
    if src: os.remove(path)
    sys.exit(1)
if src: git("rm", "-q", src)
git("add", path, "feed.xml")
git(*ID, "commit", "-m", f"コラム追加 {aid}")
git("push", "origin", BR); print("公開しました", now.strftime("%H:%M"))
