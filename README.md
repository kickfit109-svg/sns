# コラム用フィード

`articles/` の記事から `feed.xml`（RSS 2.0）を作ります。1日3本です。

- 朝 `articles/YYYY-MM-DD-1.json`、昼 `-2`：【コラム】
- 夜 `-3`：【八王子と生きる。】（事実 → 問題 → 私はこうしたい の順。見出しは付けず、空の段落 `""` で区切る）。見本は `samples/series.json`（公開はされません）
- 夜は2026年12月29日から、朝・昼は12月30日から公開します。同じ日に夜の記事を追加するときは末尾 `-4`
- 確かめる：`python3 build_feed.py`（NG があれば feed.xml は更新されません）
- その回の公開時刻：`python3 publish_time.py YYYY-MM-DD-N`（昼と夜は毎日変わります。朝は5:06以後、書き終わりしだい載せ、6:04ごろのボネクタの読み込みで公開されます。表示される日時は6:00〜6:03）
- 公開する：`python3 publish.py YYYY-MM-DD-N`

## 予備の記事
その回の記事が用意できないときに使います。`reserve/column-001.json`（朝・昼用）、`reserve/series-001.json`（夜用）。
- 確かめる：`python3 build_feed.py --reserve`
- 保存する：`python3 publish.py --stock`（公開はされません）
- 使う：`python3 publish.py YYYY-MM-DD-N --from reserve/xxx.json`
