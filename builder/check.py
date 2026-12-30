# -*- coding: utf-8 -*-
"""記事データの機械チェック。  python3 builder/check.py  （問題があれば終了コード1）"""
import json, os, re, glob, sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "builder", "articles")
THEMES = {"筋トレの基本", "ダイエット", "ジム選び", "続け方", "体の悩み", "地域"}
ALLOWED_YEN = {"0", "2,000", "9,900", "14,850", "19,800", "2,900", "3,300", "4,950", "6,600", "118,800", "15,000", "10,000", "5,000"}
BANNED = ["パーソナルジム109", "月4回", "2,475円", "平日昼割", "いかがでしたか", "と言えるでしょう", "結論から言うと", "単なる", "こそが重要", "可能性を秘め", "さあ、",
          "必ずやせ", "必ず痩せ", "絶対にやせ", "絶対に痩せ", "確実にやせ", "確実に痩せ", "八王子一", "日本一", "業界最安",
          "お客様の声", "会員さんの声", "Aさん", "Bさん", "さん（", "ビフォーアフター"]
VOID = {"br", "img", "hr", "meta", "link", "input"}

class Bal(HTMLParser):
    def __init__(self):
        super().__init__(); self.stack = []; self.err = []
    def handle_starttag(self, t, a):
        if t not in VOID: self.stack.append(t)
    def handle_endtag(self, t):
        if t in VOID: return
        if not self.stack or self.stack[-1] != t: self.err.append(f"閉じタグの不一致 </{t}>")
        else: self.stack.pop()

errors, titles, slugs = [], {}, set()
data = []
for f in sorted(glob.glob(os.path.join(ART, "*.json"))):
    try:
        a = json.load(open(f, encoding="utf-8"))
    except Exception as e:
        errors.append(f"{f}: JSONとして読めません {e}"); continue
    data.append((f, a)); slugs.add(a.get("slug"))

for f, a in data:
    n = os.path.basename(f)
    def E(m): errors.append(f"{n}: {m}")
    for k in ["slug", "theme", "title", "desc", "date", "answer", "body"]:
        if not a.get(k): E(f"{k} がありません")
    if a.get("slug") + ".json" != n: E("slug とファイル名が違います")
    if not re.fullmatch(r"[a-z0-9-]+", a.get("slug", "")): E("slug は英小文字・数字・ハイフンだけ")
    if a.get("theme") not in THEMES: E(f"theme が一覧にありません: {a.get('theme')}")
    if not re.fullmatch(r"20\d\d-\d\d-\d\d", a.get("date", "")): E("date は YYYY-MM-DD")
    if a.get("title") in titles: E(f"タイトル重複: {titles[a['title']]}")
    titles[a.get("title")] = n
    if not 60 <= len(a.get("desc", "")) <= 140: E(f"desc の長さ {len(a.get('desc',''))}字（60〜140字）")
    body = a.get("body", "")
    text = re.sub(r"<[^>]+>", "", body); text = re.sub(r"\s+", "", text)
    if a.get("date", "") > "2026-12-04" and not 1200 <= len(text) <= 3000:  # 初回8本は対象外
        E(f"本文 {len(text)}字（1,200〜2,500字が目安）")
    h2 = re.findall(r"<h2>(.*?)</h2>", body)
    if not 4 <= len(h2) <= 7: E(f"h2 が {len(h2)}個（4〜6個）")
    if h2 and "テングジム" not in h2[-1]: E("最後の h2 は「テングジム〜」の節にする")
    if re.search(r"<(h1|script|style|iframe)", body + a.get("answer", "")): E("本文に h1/script/style/iframe は使えません")
    b = Bal(); b.feed(body); b.close()
    if b.err or b.stack: E(f"HTMLの閉じ忘れ {b.err[:2]} {b.stack[:3]}")
    allt = a.get("title", "") + a.get("desc", "") + a.get("answer", "") + body
    for w in BANNED:
        if w in allt: E(f"使わない表現: 「{w}」")
    for y in re.findall(r"([\d,]+)\s*円", allt):
        if y not in ALLOWED_YEN: E(f"FACTS.md に無い金額: {y}円（他店の料金や根拠のない金額は書かない）")
    for r in a.get("related", []):
        if r not in slugs: E(f"related の記事が存在しません: {r}")
    for s in a.get("sources", []):
        if not str(s.get("url", "")).startswith("https://"): E("sources の url は https:// で")
    if re.search(r"[\U0001F300-\U0001FAFF]", allt): E("絵文字は使わない")

if errors:
    print("NG"); print("\n".join(errors)); sys.exit(1)
print(f"OK {len(data)}本")
