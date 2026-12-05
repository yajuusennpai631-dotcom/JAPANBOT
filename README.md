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

## 初期実装範囲

- Botの起動・終了管理と `/status`
- FastAPIとSQLiteの同一プロセス起動
- 政治制度データベースの初期スキーマ
- スキーマバージョン管理
- Railwayヘルスチェック
