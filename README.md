# JAPANBOT

Discord上で日本の政治制度を参考にした仮想国家シミュレーションを運営するためのBot・Web API基盤です。実在の政府機関とは独立したシミュレーションであり、現実の法的効力はありません。

## 構成

- Python 3.12
- discord.py: Discord Bot / Slash Commands
- FastAPI: Web管理画面向けAPI・ヘルスチェック
- SQLite: 永続データストア
- Railway Volume: SQLiteファイルの永続保存

## Railway設定

アプリケーションサービスに次の環境変数を設定します。

| 変数 | 必須 | 説明 |
|---|---|---|
| `BOT_TOKEN` | Bot稼働時は必須 | Discord Botトークン |
| `DATABASE_PATH` | 推奨 | SQLiteファイルのパス。Railwayでは `/data/japanbot.db` |
| `PORT` | 不要 | Railwayが自動設定 |

Railway Volumeをアプリケーションサービスの `/data` にマウントしてください。Volumeをマウントしない場合、コンテナ再作成時にローカルDBファイルは失われる可能性があります。

`BOT_TOKEN` が未設定の場合、Web APIのみ起動します。トークンはGitHubへ登録しないでください。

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

SQLiteはWALモードと外部キー制約を有効にしています。単一Railwayインスタンスでの利用を前提とし、複数レプリカから同じSQLiteファイルを共有しないでください。

## 初期実装範囲

- Botの起動・終了管理
- `/status` スラッシュコマンド
- FastAPIとの同一プロセス起動
- SQLite初期化・接続確認
- Railwayヘルスチェック用エンドポイント

国民・政党・議会・法案・選挙などのドメイン機能は、この基盤の上に段階的に追加します。
