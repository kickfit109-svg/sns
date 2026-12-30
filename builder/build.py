# -*- coding: utf-8 -*-
"""
テングジム コラム生成スクリプト
  使い方:  python3 builder/build.py
  builder/articles/*.json を読み、public/column/ 以下・public/sitemap.xml・
  public/index.html のコラム欄（COLUMN:START〜END の間）を作り直す。
"""
import json, os, sys, html, glob, datetime
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "public")
ART_DIR = os.path.join(ROOT, "builder", "articles")

ARTICLES = []
for f in glob.glob(os.path.join(ART_DIR, "*.json")):
    with open(f, encoding="utf-8") as fp:
        ARTICLES.append(json.load(fp))
# 新しい順（同じ日付はスラッグ順で固定）
ARTICLES.sort(key=lambda a: (a["date"], a["slug"]), reverse=True)

SITE = "https://takaogym.netlify.app"
BRAND = "テングジム"
LINE = "https://lin.ee/vKigcTZ"
IG = "https://www.instagram.com/takao_workout109/"
MAP = "https://maps.app.goo.gl/MYJMQxk2FULZdeNe9"
OGP = SITE + "/ogp.jpg"

BY_SLUG = {a["slug"]: a for a in ARTICLES}
LATEST = max(a["date"] for a in ARTICLES)

def jdate(d):
    y, m, dd = d.split("-")
    return f"{int(y)}年{int(m)}月{int(dd)}日"

def related(a, n=3):
    out = [s for s in a.get("related", []) if s in BY_SLUG and s != a["slug"]]
    for b in ARTICLES:  # 足りなければ同じテーマ→新しい順で補う
        if len(out) >= n: break
        if b["slug"] != a["slug"] and b["slug"] not in out and b["theme"] == a["theme"]:
            out.append(b["slug"])
    for b in ARTICLES:
        if len(out) >= n: break
        if b["slug"] != a["slug"] and b["slug"] not in out:
            out.append(b["slug"])
    return out[:n]

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:"Noto Sans JP",-apple-system,"Hiragino Sans",Meiryo,sans-serif;color:#1d2621;background:#fff;line-height:1.85;font-size:16px;-webkit-text-size-adjust:100%}
a{color:#2f5d46}
h1,article h2,.cta .big,.theme h2{font-family:"Zen Maru Gothic","Noto Sans JP",sans-serif}
.hd{position:sticky;top:0;z-index:10;background:rgba(255,255,255,.94);backdrop-filter:blur(10px);border-bottom:1px solid #e3e7e3;display:flex;align-items:center;justify-content:space-between;padding:8px 14px}
.hd a.logo{color:#1d2621;text-decoration:none;font-weight:700;font-size:14px;display:flex;align-items:center;gap:8px;line-height:1.3}
.hd a.logo img{width:32px;height:32px}
.hd a.logo small{display:block;font-weight:400;font-size:10px;color:#7c857f;letter-spacing:.04em}
.btn-line{display:inline-block;background:#06c755;color:#fff;text-decoration:none;font-weight:700;border-radius:999px;padding:8px 16px;font-size:14px;white-space:nowrap}
.wrap{max-width:720px;margin:0 auto;padding:20px 18px 40px}
.bc{font-size:12px;color:#777;margin-bottom:14px}
.bc a{color:#777}
.tag{display:inline-block;font-size:12px;font-weight:700;color:#c94a1f;border:1px solid #ea5a2c;border-radius:4px;padding:0 8px;margin-bottom:8px}
h1{font-size:24px;line-height:1.45;font-weight:800;margin-bottom:10px}
.meta{font-size:12px;color:#777;margin-bottom:20px}
.answer{background:#fbf6ee;border-left:5px solid #ea5a2c;border-radius:6px;padding:14px 16px;margin-bottom:28px}
.answer b{display:block;font-size:13px;color:#c94a1f;margin-bottom:4px}
article h2{font-size:20px;line-height:1.5;margin:36px 0 12px;padding-bottom:6px;border-bottom:2px solid #1d2621}
article h3{font-size:17px;margin:22px 0 6px}
article p{margin-bottom:14px}
article ul,article ol{margin:0 0 16px 1.4em}
article li{margin-bottom:6px}
ul.check{list-style:none;margin-left:0}
ul.check li:before{content:"✓ ";color:#06c755;font-weight:800}
ul.warn{background:#fff3f3;border-radius:6px;padding:12px 16px 12px 2.2em}
.tbl{width:100%;border-collapse:collapse;margin:6px 0 18px;font-size:14px}
.tbl th,.tbl td{border:1px solid #ddd;padding:8px 10px;text-align:left;vertical-align:top}
.tbl th{background:#f5f7f4;white-space:nowrap}
.cta{background:#1d2621;color:#fff;border-radius:12px;padding:22px 18px;margin:40px 0 28px;text-align:center}
.cta p{margin-bottom:6px}
.cta .big{font-size:20px;font-weight:800;line-height:1.5}
.cta .big em{font-style:normal;color:#ffb27d}
.cta .small{font-size:13px;opacity:.85}
.cta .btn-line{font-size:17px;padding:14px 28px;margin-top:12px}
.author{border:1px solid #e5e5e5;border-radius:8px;padding:14px 16px;font-size:13px;color:#444;margin-bottom:24px}
.author b{color:#111}
.src{font-size:13px;color:#555;margin-bottom:24px}
.src h2{font-size:15px;border:none;margin:0 0 6px;padding:0}
.src ul{margin-left:1.2em}
.rel h2{font-size:17px;margin:0 0 10px;border:none;padding:0}
.cards{list-style:none;margin:0;padding:0}
.cards li{margin:0 0 10px}
.cards a{display:block;background:#fff;border:1px solid #e3e7e3;border-radius:8px;padding:12px 14px;text-decoration:none;color:#1d1d1f;font-weight:700;font-size:15px;line-height:1.5}
.cards a span{display:block;font-size:11px;font-weight:700;color:#c94a1f;margin-bottom:2px}
.cards a:active{background:#fafafa}
.lead{margin-bottom:22px}
.theme h2{font-size:18px;margin:26px 0 10px;border-left:5px solid #ea5a2c;padding-left:10px}
.ft{background:#f5f7f4;font-size:13px;color:#444;padding:24px 18px 90px;text-align:center;line-height:1.8}
.ft a{color:#444}
.ft b{color:#111;font-size:14px}
.fixed{position:fixed;left:0;right:0;bottom:0;background:rgba(255,255,255,.96);border-top:1px solid #e5e5e5;padding:10px 16px;text-align:center;z-index:20}
.fixed .btn-line{display:block;max-width:420px;margin:0 auto;font-size:16px;padding:12px}
@media(min-width:768px){h1{font-size:30px}.wrap{padding-top:32px}}
"""

def esc(s): return html.escape(s, quote=True)

def header():
    return f"""<header class="hd"><a class="logo" href="/"><img src="/img/logo-96.png" alt="" width="32" height="32"><span>{BRAND}<small>八王子・高尾・狭間</small></span></a><a class="btn-line" href="{LINE}" data-line="column_header" target="_blank" rel="noopener">LINEで体験予約</a></header>"""

def cta():
    return f"""<div class="cta">
<p class="small">高尾・狭間・めじろ台から通いやすい</p>
<p class="big">1回20分・月3回9,900円〜<br>体験2,000円 → <em>当日入会で0円</em></p>
<p class="small">運動初心者大歓迎／相談だけでもOK／無理な勧誘なし</p>
<a class="btn-line" href="{LINE}" data-line="column_cta" target="_blank" rel="noopener">LINEで体験を予約する</a>
<p class="small"><a href="/">高尾・狭間のパーソナルジム「テングジム」の料金・アクセスを見る</a></p>
</div>"""

def author():
    return f"""<div class="author"><b>この記事について</b><br>{BRAND}（東京都八王子市狭間町）が、筋トレやジム選びでよく聞かれる疑問に答えるために書いています。体や健康に関する数字は、公的機関などの資料をもとにしています。運営者は川上一樹です。</div>"""

def footer():
    return f"""<footer class="ft"><b>{BRAND}</b><br>〒193-0941 東京都八王子市狭間町1455-5 メゾンドノア狭間1F<br>京王高尾線「狭間駅」徒歩4分／JR・京王「高尾駅」南口徒歩14分<br>営業時間 6:00〜23:00（完全予約制）<br><a href="/">トップ</a>　<a href="/column/">コラム一覧</a>　<a href="{IG}" data-ig="column_footer" target="_blank" rel="noopener">Instagram</a>　<a href="{MAP}" target="_blank" rel="noopener">Googleマップ</a>　<a href="/privacy/">プライバシーポリシー</a></footer>
<div class="fixed"><a class="btn-line" href="{LINE}" data-line="column_sticky" target="_blank" rel="noopener">LINEで体験予約（当日入会で体験0円）</a></div>
<script src="/assets/config.js"></script>
<script src="/assets/track.js"></script>"""

def head(title, desc, url, jsonld):
    ld = "\n".join(f'<script type="application/ld+json">{json.dumps(j, ensure_ascii=False)}</script>' for j in jsonld)
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta name="robots" content="index,follow">
<meta property="og:type" content="article">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{OGP}">
<meta property="og:site_name" content="{BRAND}">
<meta property="og:locale" content="ja_JP">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#ffffff">
<link rel="icon" type="image/png" href="/favicon.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Zen+Maru+Gothic:wght@500;700&family=Noto+Sans+JP:wght@400;500;700&display=swap" media="print" onload="this.media='all'">
<meta name="format-detection" content="telephone=no">
<style>{CSS}</style>
{ld}
</head>
<body>
"""

def org():
    return {"@type": "ExerciseGym", "@id": SITE + "/#gym", "name": BRAND, "url": SITE + "/"}

def breadcrumb(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}

def write(path, s):
    full = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(s)

def card(a):
    return f'<li><a href="/column/{a["slug"]}/"><span>{esc(a["theme"])}</span>{esc(a["title"])}</a></li>'

# ---- 記事ページ
for a in ARTICLES:
    url = f'{SITE}/column/{a["slug"]}/'
    page_title = f'{a["title"]}｜{BRAND}'
    art_ld = {"@context": "https://schema.org", "@type": "Article",
              "headline": a["title"], "description": a["desc"], "image": [OGP],
              "datePublished": a["date"], "dateModified": a.get("updated", a["date"]),
              "author": {"@type": "Person", "name": "川上一樹", "jobTitle": "テングジム 運営者"},
              "publisher": {**org(), "image": OGP},
              "mainEntityOfPage": url, "inLanguage": "ja"}
    bc = breadcrumb([(BRAND, SITE + "/"), ("コラム", SITE + "/column/"), (a["title"], url)])
    src = ""
    if a.get("sources"):
        src = '<div class="src"><h2>参考にした資料</h2><ul>' + "".join(
            f'<li><a href="{x["url"]}" target="_blank" rel="noopener">{esc(x["name"])}</a></li>' for x in a["sources"]) + "</ul></div>"
    rel = '<div class="rel"><h2>あわせて読みたい</h2><ul class="cards">' + "".join(card(BY_SLUG[r]) for r in related(a)) + "</ul></div>"
    s = head(page_title, a["desc"], url, [art_ld, bc]) + header() + f"""
<main class="wrap">
<nav class="bc"><a href="/">高尾のパーソナルジム「テングジム」</a> ＞ <a href="/column/">コラム</a> ＞ {esc(a["theme"])}</nav>
<article>
<span class="tag">{esc(a["theme"])}</span>
<h1>{esc(a["title"])}</h1>
<p class="meta">公開日 <time datetime="{a["date"]}">{jdate(a["date"])}</time>　{BRAND}</p>
<div class="answer"><b>先に答え</b>{a["answer"]}</div>
{a["body"].strip()}
</article>
{cta()}
{author()}
{src}
{rel}
</main>
""" + footer() + "\n</body>\n</html>\n"
    write(f'column/{a["slug"]}/index.html', s)

# ---- 一覧ページ
themes = []
for a in ARTICLES:
    if a["theme"] not in themes: themes.append(a["theme"])
hub_url = SITE + "/column/"
hub_title = f"筋トレ・ダイエット・ジム選びのコラム｜高尾・八王子の{BRAND}"
hub_desc = f"高尾・狭間のパーソナルジム「テングジム」が、筋トレの回数や時間、ダイエット、パーソナルジムの料金や体験など、よくある疑問に答えるコラムです。"
coll_ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": hub_title, "description": hub_desc, "url": hub_url,
           "isPartOf": {"@type": "WebSite", "name": BRAND, "url": SITE + "/"},
           "mainEntity": {"@type": "ItemList", "itemListElement": [
               {"@type": "ListItem", "position": i + 1, "url": f'{SITE}/column/{a["slug"]}/', "name": a["title"]} for i, a in enumerate(ARTICLES)]}}
blocks = '<section class="theme"><h2>新着</h2><ul class="cards">' + "".join(card(a) for a in ARTICLES[:5]) + "</ul></section>"
for t in themes:
    blocks += f'<section class="theme"><h2>{esc(t)}</h2><ul class="cards">' + "".join(card(a) for a in ARTICLES if a["theme"] == t) + "</ul></section>"
s = head(hub_title, hub_desc, hub_url, [coll_ld, breadcrumb([(BRAND, SITE + "/"), ("コラム", hub_url)])]).replace('og:type" content="article"', 'og:type" content="website"') + header() + f"""
<main class="wrap">
<nav class="bc"><a href="/">トップ</a> ＞ コラム</nav>
<h1>筋トレ・ダイエット・ジム選びのコラム</h1>
<p class="lead">高尾・狭間のパーソナルジム「テングジム」が、筋トレを始める人によく聞かれる疑問に答えています。運動が久しぶりの人も、まずは気になる記事から読んでみてください。</p>
{blocks}
{cta()}
</main>
""" + footer() + "\n</body>\n</html>\n"
write("column/index.html", s)

# ---- sitemap
urls = [(SITE + "/", LATEST, "1.0"), (SITE + "/column/", LATEST, "0.8")] + \
       [(f'{SITE}/column/{a["slug"]}/', a.get("updated", a["date"]), "0.7") for a in ARTICLES] + \
       [(SITE + "/privacy/", "2026-12-02", "0.2")]
sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
    f"  <url><loc>{u}</loc><lastmod>{d}</lastmod><priority>{p}</priority></url>\n" for u, d, p in urls) + "</urlset>\n"
write("sitemap.xml", sm)

# ---- トップページのコラム欄（最新4本）
idx = os.path.join(OUT, "index.html")
with open(idx, encoding="utf-8") as fp:
    top = fp.read()
S, E = "<!-- COLUMN:START", "<!-- COLUMN:END -->"
a0 = top.index(S); a0 = top.index("-->", a0) + 3
b0 = top.index(E)
items = "\n".join(f'      <li><a href="/column/{a["slug"]}/"><span>{esc(a["theme"])}</span>{esc(a["title"])}</a></li>' for a in [x for x in ARTICLES if x["slug"] not in ("takao-personal-gym-erabikata", "takao-gym-shurui", "hazama-mejirodai-personal-gym")][:3])
PINNED = [s for s in ["takao-personal-gym-erabikata", "takao-gym-shurui", "hazama-mejirodai-personal-gym"] if s in BY_SLUG]
pinned = "\n".join(f'      <li><a href="/column/{s}/"><span>高尾でジムを探している方へ</span>{esc(BY_SLUG[s]["title"])}</a></li>' for s in PINNED)
sec = f"""
<section class="band warm" id="column">
  <div class="wrap">
    <div class="sec-t"><span class="en-t">COLUMN</span><h2>筋トレの疑問に<br>答えるコラム</h2></div>
    <ul class="col-list">
{pinned}
{items}
    </ul>
    <p class="col-more"><a href="/column/">コラムをすべて見る →</a></p>
  </div>
</section>
"""
top = top[:a0] + sec + top[b0:]
with open(idx, "w", encoding="utf-8") as fp:
    fp.write(top)
print(f"built {len(ARTICLES)} articles (latest {LATEST})")
