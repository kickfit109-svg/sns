"""その回の公開時刻（日本時間）を出す。使い方：python3 publish_time.py YYYY-MM-DD-N
昼と夜の時刻は、前の日と必ず30分以上ずれる。
朝は 6:04 ごろのボネクタの読み込み（毎時4分ごろ）に間に合わせるため、5:04 の読み込みのあと、5時台のうちにフィードへ載せる。
記事に付く朝の日時は stamp() の 6:00〜6:03。"""
import re, sys
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))
# 回: (はじまり, 幅の分数)  朝 5:06〜5:10（表示は6時台） / 昼 12:05〜13:45 / 夜 18:15〜20:15
WINDOW = {1: ((5, 6), 5), 2: ((12, 5), 100), 3: ((18, 15), 120), 4: ((18, 15), 120)}  # 4 は同じ日の夜の追加分

def when(aid):
    m = re.fullmatch(r"(\d{4}-\d\d-\d\d)-([1-4])", aid)
    if not m: sys.exit("NG 記事番号は YYYY-MM-DD-1〜4")
    day, slot = datetime.fromisoformat(m[1]), int(m[2])
    (h, mi), width = WINDOW[slot]
    frac = (day.toordinal() * 0.6180339887 + slot * 0.29) % 1
    return day.replace(hour=h, minute=mi, tzinfo=JST) + timedelta(minutes=int(width * frac))

def stamp(aid, now):
    """記事に付ける日時。朝の回を6時前に載せるときだけ 6:00〜6:03 にする"""
    if not aid.endswith("-1"): return now
    day = datetime.fromisoformat(aid[:10]).replace(tzinfo=JST)
    return max(now, day.replace(hour=6, minute=day.toordinal() % 4))

if __name__ == "__main__":
    t = when(sys.argv[1]); left = int((t - datetime.now(JST)).total_seconds() // 60)
    print(t.strftime("%Y-%m-%dT%H:%M:00[Asia/Tokyo]"), f"（あと{left}分）" if left > 0 else "（過ぎているのですぐ公開）")
