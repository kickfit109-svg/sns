# コラム用フィード

`articles/` の記事から `feed.xml`（RSS 2.0）を作ります。1日3本です。

- 朝 `articles/YYYY-MM-DD-1.json`、昼 `-2`：【コラム】
- 夜 `-3`：【八王子と生きる。】（■事実 → ■問題 → ■私はこうしたい）。見本は `samples/series.json`（公開はされません）
- 確かめる：`python3 build_feed.py`（NG があれば feed.xml は更新されません）
- その回の公開時刻：`python3 publish_time.py YYYY-MM-DD-N`（毎日変わります）
- 公開する：`python3 publish.py YYYY-MM-DD-N`
