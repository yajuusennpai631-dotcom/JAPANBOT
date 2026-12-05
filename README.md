# JAPANBOT

Discord上で日本の政治制度を参考にした仮想国家シミュレーションを運営するためのBot・Web API基盤です。実在の政府機関とは独立したシミュレーションであり、現実の法的効力はありません。

## 構成

- Python 3.12
- discord.py: Discord Bot / Slash Commands
- FastAPI: Web管理画面向けAPI・ヘルスチェック
- PostgreSQL: 永続データストア（接続確認基盤）
- Railway: アプリケーションとDBのホスティング

## Railway設定

アプリケーションサービスに次の環境変数を設定します。

| 変数 | 必須 | 説明 |
|---|---|---|
| `BOT_TOKEN` | Bot稼働時は必須 | Discord Botトークン |
| `DATABASE_URL` | 推奨 | Railway PostgreSQLの接続URL |
| `PORT` | 不要 | Railwayが自動設定 |

`BOT_TOKEN` が未設定の場合、Web APIのみ起動します。トークンを設定するとBotがDiscordへ接続します。トークンはGitHubへ登録しないでください。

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
- `GET /health/ready`: DB接続を含む準備状態
- `GET /docs`: APIドキュメント

## 初期実装範囲

- Botの起動・終了管理
- `/status` スラッシュコマンド
- FastAPIとの同一プロセス起動
- PostgreSQL接続確認
- Railwayヘルスチェック用エンドポイント

国民・政党・議会・法案・選挙などのドメイン機能は、この基盤の上に段階的に追加します。
