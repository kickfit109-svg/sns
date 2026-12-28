"""その回の公開時刻（日本時間）を出す。使い方：python3 publish_time.py YYYY-MM-DD-N
同じ回の時刻は、前の日と必ず30分以上ずれる。"""
import re, sys
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))
# 回: (はじまり, 幅の分数)  朝 7:10〜8:50 / 昼 12:05〜13:45 / 夜 18:15〜20:15
WINDOW = {1: ((7, 10), 100), 2: ((12, 5), 100), 3: ((18, 15), 120), 4: ((18, 15), 120)}  # 4 は同じ日の夜の追加分

def when(aid):
    m = re.fullmatch(r"(\d{4}-\d\d-\d\d)-([1-4])", aid)
    if not m: sys.exit("NG 記事番号は YYYY-MM-DD-1〜4")
    day, slot = datetime.fromisoformat(m[1]), int(m[2])
    (h, mi), width = WINDOW[slot]
    frac = (day.toordinal() * 0.6180339887 + slot * 0.29) % 1
    return day.replace(hour=h, minute=mi, tzinfo=JST) + timedelta(minutes=int(width * frac))

if __name__ == "__main__":
    t = when(sys.argv[1]); left = int((t - datetime.now(JST)).total_seconds() // 60)
    print(t.strftime("%Y-%m-%dT%H:%M:00[Asia/Tokyo]"), f"（あと{left}分）" if left > 0 else "（過ぎているのですぐ公開）")
