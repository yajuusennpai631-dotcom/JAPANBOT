# JAPANBOT

Discord上で日本の政治制度を参考にした仮想国家シミュレーションを運営するためのBot・Web API基盤です。実在の政府機関とは独立したシミュレーションであり、現実の法的効力はありません。

## 構成

- Python 3.12
- discord.py: Discord Bot / Slash Commands
- FastAPI: Web管理画面向けAPI・ヘルスチェック
- SQLite: 永続データストア
- Railway Volume: SQLiteファイルの永続保存

## データモデル

- 国民・政党・党員所属
- 衆議院・参議院・議員
- 選挙・候補者・秘密投票
- 法案・委員会・委員会所属・議決
- 内閣・大臣
- 裁判事件・裁判官
- 都道府県・市区町村
- 変更履歴（監査ログ）

初回起動時にスキーマを作成し、衆議院・参議院の初期設定を登録します。スキーマのバージョンは `schema_migrations` で管理します。

## Railway設定

| 変数 | 必須 | 説明 |
|---|---|---|
| `BOT_TOKEN` | Bot稼働時は必須 | Discord Botトークン |
| `DATABASE_PATH` | 推奨 | Railwayでは `/data/japanbot.db` |
| `PORT` | 不要 | Railwayが自動設定 |

Railway Volumeをアプリケーションサービスの `/data` にマウントしてください。トークンはGitHubへ登録しないでください。

## 起動

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.main
```

Windowsでは仮想環境の有効化に `.venv\\Scripts\\activate` を使用します。

## Discordコマンド

| コマンド | 機能 |
|---|---|
| `/register` | Discordアカウントを国民として登録 |
| `/citizen` | 自分の国民情報を確認 |
| `/party-create` | 政党を設立（設立者が初代代表者） |
| `/party-list` | 活動中の政党一覧を表示 |
| `/party-info` | 政党の詳細と代表者・党員数を表示 |
| `/party-join` | 政党に加入 |
| `/party-leave` | 所属政党から脱退 |
| `/party-transfer` | 同じ政党の党員へ代表者を引き継ぐ |

国民は同時に1つの政党にのみ所属できます。代表者は、先に代表者を引き継がない限り脱退できません。政党の設立・加入・脱退・代表者交代は監査ログに記録されます。これらのコマンドはDiscordのスラッシュコマンドです。

## エンドポイント

- `GET /health`: アプリケーションとBotの状態
- `GET /health/ready`: SQLite接続を含む準備状態
- `GET /docs`: APIドキュメント

SQLiteはWALモード、外部キー制約、5秒のbusy timeoutを有効にしています。単一Railwayインスタンスでの利用を前提とし、複数レプリカから同じSQLiteファイルを共有しないでください。

## 制度上の安全策

- 選挙投票は国民IDと投票先を同一レコードで管理しますが、投票者と投票先の対応を一般向けAPIに公開しない設計とします。
- 投票記録と監査ログはDBトリガーで更新・削除を禁止しています。
- 管理者向け機能を追加する際も、管理者が直接法案を可決したり裁判結果を書き換えたりできる設計にはしません。
- このシステム内の決定はシミュレーション上のもので、現実の法的効力はありません。

## 実装済み範囲

- Botの起動・終了管理と `/status`
- FastAPIとSQLiteの同一プロセス起動
- 政治制度データベースの初期スキーマとバージョン管理
- 国民登録・国民情報確認
- 政党設立・一覧・詳細・加入・脱退
- 政党代表者の引き継ぎ
- 国民の複数政党への同時所属を防ぐDB制約
- 国民・政党操作の監査ログ
- Railwayヘルスチェック
