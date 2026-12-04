# パーソナルジム109 サイト（takaogym.netlify.app）

このブランチ `takaogym-site` が公開サイトの元データです。Netlify は `public/` をそのまま公開します。

## 毎日のコラム更新（自動）
スケジュールされたタスクが毎朝1本、次の手順で記事を追加して push します。

1. `builder/queue.json` の一番上の `"todo"` を選ぶ
2. `builder/RULES.md`（書き方）と `builder/FACTS.md`（使ってよい店の情報）に沿って `builder/articles/<slug>.json` を書く
3. `python3 builder/build.py` で `public/column/`・`public/sitemap.xml`・トップページのコラム欄を作り直す
4. `python3 builder/check.py` が OK になることを確認
5. queue の該当項目を `"done"` にして commit → push（Netlify が自動で公開）

## 手で直すとき
- 店の情報が変わったら `builder/FACTS.md` を直す（記事はここにある情報しか使わない）
- 料金などトップページの内容は `public/index.html` を直接編集する。`COLUMN:START`〜`COLUMN:END` の間は自動で上書きされるので触らない
- 記事を直したら `builder/articles/` の JSON を直して `python3 builder/build.py`
