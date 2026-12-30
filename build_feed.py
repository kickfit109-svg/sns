"""articles/*.json を確かめて feed.xml を作る。NG が1つでもあれば何も書かずに終了コード1。
--reserve を付けると、予備の記事（reserve/*.json）だけを確かめる。feed.xml は書かない。"""
import glob, html, json, os, re, sys
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from xml.etree import ElementTree

SITE = "https://hachiojikazuki.netlify.app/"
FEED = "https://raw.githubusercontent.com/kickfit109-svg/sns/vonnector-feed/feed.xml"
JST = timezone(timedelta(hours=9))
KEEP = 20
NG = ["選挙", "立候補", "出馬", "投票", "当選", "一票", "公約", "応援", "支持", "後援会", "議会へ送",
      "消防団", "体験会", "募集中", "入団", "会費", "KickFit", "Kick Fit", "無料体験",
      "未来を切り拓", "誰もが輝ける", "絆を深め", "可能性を秘め", "共に歩んで", "改革します", "実現します", "お約束します"]

# 夜の回（末尾 -3。同じ日の追加分は -4）は新シリーズ。見出しは付けず、3つのまとまりを空の段落 "" で区切る
SERIES = "【八王子と生きる。】"
RESERVE = "--reserve" in sys.argv
NG_SERIES = ["市議", "議員", "任期", "告示", "約束", "任せてください", "私なら", "私が変え", "変えてみせ",
             "実現させ", "実現し", "してみせます", "無償化し", "怠慢", "無駄", "失政", "許せない", "おかしい"]

def load():
    out, errs, titles = [], [], {}
    for p in sorted(glob.glob("reserve/*.json" if RESERVE else "articles/*.json")):
        n = os.path.basename(p)[:-5]
        a = json.load(open(p, encoding="utf-8"))
        body = "".join(a["paragraphs"]); text = a["title"] + body + a["source"]
        e = lambda m: errs.append(f"{n}: {m}")
        if not re.fullmatch(r"(column|series)-\d\d\d" if RESERVE else r"\d{4}-\d\d-\d\d-[1-4]", n): e("ファイル名")
        series = n.startswith("series-") or n.endswith(("-3", "-4")) and not RESERVE; head = SERIES if series else "【コラム】"
        if not a["title"].startswith(head): e(f"タイトルは{head}で始める")
        if len(a["title"]) > 50: e("タイトルが50文字超")
        lo, hi = (250, 550) if series else (150, 450)
        if not lo <= len(body) <= hi: e(f"本文が{len(body)}字（{lo}〜{hi}字）")
        if series:
            parts = "\n".join(a["paragraphs"]).split("\n\n")
            if len(parts) != 3 or any(not t.strip() or t != t.strip() for t in parts): e('空の段落 "" 2つで、3つのまとまりに分ける')
            if any(re.match(r"[■●◆▼【]|(事実|問題|課題|私はこうしたい)([：:」]|$)", t) for t in a["paragraphs"]): e("見出しは付けない")
        if not a["source"].startswith("参考："): e("参考資料がない")
        if not a.get("source_urls") or any(not u.startswith("https://") for u in a["source_urls"]): e("source_urls がない")
        if any(not re.match(r"https://([\w-]+\.)*(city\.hachioji\.tokyo\.jp|metro\.tokyo\.(lg\.)?jp|go\.jp)/", u) for u in a.get("source_urls", [])): e("公的機関以外の出典")
        for w in NG + (NG_SERIES if series else []):
            if w in text: e(f"使わない言葉「{w}」")
        if a["title"] in titles: e(f"タイトルが {titles[a['title']]} と同じ")
        titles[a["title"]] = n
        a["when"] = datetime.fromisoformat(a["date"]); a["id"] = n
        if a["when"].tzinfo is None: e("date に +09:00 がない")
        elif a["when"] > datetime.now(JST) + timedelta(minutes=60 if n.endswith("-1") and a["when"].hour == 6 else 5): e("date が未来")
        out.append(a)
    return out, errs

arts, errs = load()
if errs:
    print("NG\n" + "\n".join(errs)); sys.exit(1)
if RESERVE:
    print(f"OK 予備 コラム{sum(a['id'].startswith('column') for a in arts)}本・シリーズ{sum(a['id'].startswith('series') for a in arts)}本")
    sys.exit(0)
arts.sort(key=lambda a: a["when"], reverse=True)
x = html.escape
items = []
for a in arts[:KEEP]:
    gap = [""] if "" in a["paragraphs"] else []
    h = "".join(f"<p>{x(s, quote=False) or '&nbsp;'}</p>" for s in a["paragraphs"] + gap + [a["source"]])
    link = f"{SITE}?column={a['id']}"
    items.append(f"""  <item>
    <title>{x(a['title'])}</title>
    <link>{link}</link>
    <guid isPermaLink="false">kawakami-column-{a['id']}</guid>
    <pubDate>{format_datetime(a['when'])}</pubDate>
    <description><![CDATA[{h}]]></description>
    <content:encoded><![CDATA[{h}]]></content:encoded>
  </item>""")
xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>川上かずき コラム</title>
  <link>{SITE}</link>
  <description>八王子の暮らしに関わる制度や身近な話題を、市の資料などをもとに紹介するコラムです。</description>
  <language>ja</language>
  <atom:link href="{FEED}" rel="self" type="application/rss+xml"/>
  <lastBuildDate>{format_datetime(arts[0]['when'])}</lastBuildDate>
{chr(10).join(items)}
</channel>
</rss>
"""
ElementTree.fromstring(xml.encode())
open("feed.xml", "w", encoding="utf-8").write(xml)
print(f"OK {len(arts)}本（最新：{arts[0]['title']}）")
