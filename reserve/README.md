# reserve — kickfit109 の自前予約システム

「LINE から 24時間予約できて、毎月の予約システム代がかからない」を目指した、小さく始める予約システムです。
レイディバードカラー斉藤さんの記事のコツ「①いきなり全部作らない」に沿って、**まずは予約が取れること** に絞っています。

## いまできること（v0.1）

| 機能 | 内容 |
|------|------|
| 24時間予約 | メニュー → 日にち → 空き時間 → お名前 で予約完了。スマホ向けの画面 |
| 15分単位の枠 | `slot_minutes` で変更可（30分などにも） |
| 出勤人数で枠を自動計算 | 管理画面で出勤を入れると、同時に受けられる人数が自動で決まる。未登録の日は `default_staff` 人 |
| 二重予約の防止 | 同時に同じ枠が押されても、あとの人には「埋まりました」と表示 |
| お客様によるキャンセル | 予約完了ページ（URL）から。期限は `cancel_deadline_minutes`（既定 3時間前） |
| LINE 連携 | LINE アプリ内（LIFF）から予約すると、予約完了 LINE が自動で届く |
| 前日・当日朝のお知らせ | 「行きます」ボタン付き。押されると管理画面で「来店確認済み」に |
| 管理画面 | 日ごとの予約一覧・状態変更（来店／キャンセル／無断キャンセル）・手入力の予約・出勤登録・15分ごとの埋まり具合 |

LINE の設定をしなくても、Web の予約サイトとしてそのまま動きます（LINE 送信は「下書きモード」でログに出るだけ）。

## 1. まず手元で動かしてみる

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export RESERVE_ADMIN_PASSWORD=好きなパスワード
python -m reserve serve
```

- 予約画面: http://localhost:8000/
- 管理画面: http://localhost:8000/admin

## 2. お店の情報を入れる

`reserve/store.example.json` を `data/store.json` にコピーして書き換えます。

| 項目 | 意味 |
|------|------|
| `name` | 店名 |
| `slot_minutes` | 予約の単位（分） |
| `open` / `close` | 営業時間 |
| `closed_weekdays` | 定休日（0=月, 1=火 … 6=日） |
| `closed_dates` | 臨時休業日 `["2026-12-31", "2027-01-01"]` |
| `booking_days_ahead` | 何日先まで予約できるか |
| `min_lead_minutes` | 何分前まで予約できるか |
| `cancel_deadline_minutes` | お客様が自分でキャンセルできる期限 |
| `default_staff` | 出勤を登録していない日の受付人数 |
| `menus` | メニュー（`minutes` は `slot_minutes` の倍数に） |

※ サンプルのメニュー名・料金は仮です。実際のメニューに置き換えてください。

## 3. LINE とつなぐ

1. [LINE Developers](https://developers.line.biz/) で **Messaging API チャネル**（公式アカウント）を用意
   - チャネルシークレット → `LINE_CHANNEL_SECRET`
   - チャネルアクセストークン（長期）→ `LINE_CHANNEL_ACCESS_TOKEN`
   - Webhook URL に `https://あなたのドメイン/line/webhook` を設定し「Webhookの利用」をオン
2. 同じプロバイダーに **LINE ログインチャネル** を作り、LIFF アプリを追加
   - エンドポイントURL: `https://あなたのドメイン/`、Scope: `openid` と `profile`
   - チャネルID → `LINE_LOGIN_CHANNEL_ID`、LIFF ID → `LIFF_ID`
3. 公式アカウントのリッチメニューに `https://liff.line.me/<LIFF ID>` を「予約する」ボタンとして置く

お客様が友だち追加すると予約リンクが自動で返信され、「予約」と送ると現在の予約と予約リンクが返ります。

## 4. お知らせ LINE を毎日送る

cron などで定期実行します（例）:

```cron
0 18 * * *  cd /path/to/sns && .venv/bin/python -m reserve remind --when day_before
0 8  * * *  cd /path/to/sns && .venv/bin/python -m reserve remind --when morning
```

同じ予約に二重で送ることはありません。

## 5. 本番で公開する

```bash
gunicorn -w 2 -b 0.0.0.0:8000 'reserve.wsgi:app'
```

- HTTPS 必須（LINE の Webhook・LIFF は HTTPS でないと動きません）。Render / Railway / Fly.io / さくらVPS など
- `RESERVE_SECRET_KEY` と `RESERVE_ADMIN_PASSWORD` は必ず設定
- データは `data/reserve.sqlite3` に保存されます。**お客様の個人情報なので、Git に入れない・毎日バックアップ**

## お客様の情報の守り方

- 管理画面はパスワード必須。フォームはすべて CSRF 対策済み
- LINE のユーザーIDは、LINE が発行した ID トークンをサーバーで確認してから保存（なりすまし防止）
- LINE Webhook は署名を確認し、偽のリクエストを受け付けない
- 「行きます」ボタンは本人の予約しか確認済みにできない
- 予約確認ページの URL は推測できないランダムな文字列

## 次に足すとよいもの（記事の「今できること」より）

使いながら、必要になった順に足していく想定です。

- [ ] 予約が埋まった日の「空いたら LINE で知らせる」（キャンセル待ち）
- [ ] 会計・レジ締め・カルテ
- [ ] 回数券／月謝・ポイント
- [ ] 売上の日次まとめ（複数店舗）
- [ ] 他の予約サイトからの予約の自動取り込み（移行期間用。いまは管理画面から手入力）
- [ ] メニューごとの担当スタッフ指定・指名予約

## テスト

```bash
python -m pytest tests/test_reserve.py
```
