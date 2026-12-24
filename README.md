# コラム用フィード

`articles/` の記事から `feed.xml`（RSS 2.0）を作ります。

- 記事を足す：`articles/YYYY-MM-DD-1.json`（夜の回は `-2`）
- 作る・確かめる：`python3 build_feed.py`（NG があれば feed.xml は更新されません）
