"""articles/*.json を確かめて feed.xml を作る。NG が1つでもあれば何も書かずに終了コード1。"""
import glob, html, json, os, re, sys
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from xml.etree import ElementTree

SITE = "https://hachiojikazuki.netlify.app/"
FEED = "https://raw.githubusercontent.com/kickfit109-svg/sns/vonnector-feed/feed.xml"
JST = timezone(timedelta(hours=9))
KEEP = 20
NG = ["選挙", "立候補", "出馬", "投票", "当選", "一票", "公約", "応援", "支持", "後援会", "議会へ送",
      "消防団", "少年野球", "ポニークラブ", "桑都クラブ", "KickFit", "Kick Fit", "無料体験",
      "未来を切り拓", "誰もが輝ける", "絆を深め", "可能性を秘め", "共に歩んで", "改革します", "実現します", "お約束します"]

def load():
    out, errs, titles = [], [], {}
    for p in sorted(glob.glob("articles/*.json")):
        n = os.path.basename(p)[:-5]
        a = json.load(open(p, encoding="utf-8"))
        body = "".join(a["paragraphs"]); text = a["title"] + body + a["source"]
        e = lambda m: errs.append(f"{n}: {m}")
        if not re.fullmatch(r"\d{4}-\d\d-\d\d-[12]", n): e("ファイル名")
        if not a["title"].startswith("【コラム】"): e("タイトルは【コラム】で始める")
        if len(a["title"]) > 50: e("タイトルが50文字超")
        if not 150 <= len(body) <= 450: e(f"本文が{len(body)}字（150〜450字）")
        if not a["source"].startswith("参考："): e("参考資料がない")
        if not a.get("source_urls") or any(not u.startswith("https://") for u in a["source_urls"]): e("source_urls がない")
        if any(not re.match(r"https://([\w-]+\.)*(city\.hachioji\.tokyo\.jp|metro\.tokyo\.(lg\.)?jp|go\.jp)/", u) for u in a.get("source_urls", [])): e("公的機関以外の出典")
        for w in NG:
            if w in text: e(f"使わない言葉「{w}」")
        if a["title"] in titles: e(f"タイトルが {titles[a['title']]} と同じ")
        titles[a["title"]] = n
        a["when"] = datetime.fromisoformat(a["date"]); a["id"] = n
        if a["when"].tzinfo is None: e("date に +09:00 がない")
        elif a["when"] > datetime.now(JST) + timedelta(minutes=5): e("date が未来")
        out.append(a)
    return out, errs

arts, errs = load()
if errs:
    print("NG\n" + "\n".join(errs)); sys.exit(1)
arts.sort(key=lambda a: a["when"], reverse=True)
x = html.escape
items = []
for a in arts[:KEEP]:
    h = "".join(f"<p>{x(s, quote=False)}</p>" for s in a["paragraphs"] + [a["source"]])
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
