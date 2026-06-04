# zoom-interpreter

Zoom Live Transcription の文字起こしを Claude API で日英双方向に翻訳し、Slack チャンネルにリアルタイム投稿する同時通訳サービス。

## アーキテクチャ

```
Zoom Meeting (Live Transcription)
  └─ Webhook (meeting.transcription_message)
        └─ FastAPI サーバー
              ├─ HMAC-SHA256 署名検証
              ├─ UtteranceBuffer（done:true のみ翻訳してノイズ削減）
              ├─ TranslationWorker（Claude API + Prompt Cache + 429 バックオフ）
              └─ SlackPoster（Token Bucket 40req/min、会議ごとにスレッド化）
```

## セットアップ

### 1. 事前準備

**Zoom Marketplace App 作成**
1. https://marketplace.zoom.us/develop/create → "General App"
2. Credentials タブ → **Webhook Secret Token** をコピー
3. Feature → Event Subscriptions → Endpoint URL に `https://<your-domain>/webhook` を設定
4. Events: Meeting → `meeting.transcription_message` を追加
5. Zoom Web Portal → Settings → "Automated captions" を ON

**Slack Bot 作成**
1. https://api.slack.com/apps → "Create New App" → "From scratch"
2. App Name: `zoom-interpreter`, Workspace: ichigo2015
3. Scopes: `chat:write`, `chat:write.public`
4. Install → **Bot User OAuth Token**（`xoxb-...`）をコピー
5. 投稿先チャンネルに Bot を追加（または `chat:write.public` スコープを使用）

### 2. 環境変数設定

```bash
cp .env.example .env
# .env を編集して各キーを設定
```

| 変数名 | 説明 |
|---|---|
| `ZOOM_WEBHOOK_SECRET_TOKEN` | Zoom Marketplace App の Webhook Secret Token |
| `ANTHROPIC_API_KEY` | Anthropic API キー |
| `SLACK_BOT_TOKEN` | `xoxb-...` 形式の Bot Token |
| `SLACK_CHANNEL_ID` | 投稿先 Slack チャンネル ID |
| `ANTHROPIC_MODEL` | 使用モデル（デフォルト: `claude-sonnet-4-6`） |
| `PORT` | サーバーポート（デフォルト: `8000`） |
| `ADMIN_KEY` | 停止 API の認証キー |

### 3. 起動

**開発環境（ngrok）**

```bash
# ターミナル 1: サービス起動
uv run python -m zoom_interpreter

# ターミナル 2: ngrok でトンネル作成
ngrok http 8000
# 表示された URL (https://xxxx.ngrok-free.app) を Zoom Webhook Endpoint URL に設定
```

**Docker / Cloud Run**

```bash
docker build -t zoom-interpreter .
docker run --env-file .env -p 8000:8000 zoom-interpreter
```

### 4. Zoom ミーティングでの有効化

1. ミーティング開始
2. ツールバーの `…` → "Captions" → "Enable Auto-Transcription" をクリック

## API エンドポイント

| エンドポイント | 説明 |
|---|---|
| `GET /health` | ヘルスチェック |
| `POST /webhook` | Zoom Webhook 受信（署名検証あり） |
| `POST /admin/stop` | グレースフルシャットダウン（`x-admin-key` ヘッダー必要） |

## 429 エラー対策

| レイヤ | 手法 |
|---|---|
| 入力削減 | `done: false` 断片を翻訳しない（約 90% 削減） |
| バッファ | `asyncio.Queue(200)` でバースト吸収 |
| 並列度制限 | `Semaphore(3)` で Claude API 同時接続数を制限 |
| Prompt Cache | System prompt キャッシュでコスト最大 97% 削減 |
| 再試行 | 指数バックオフ（1→16 秒、最大 5 回） |
| Slack 制限 | Token Bucket 40 req/min |

## サービス停止

```bash
curl -X POST http://localhost:8000/admin/stop \
  -H "x-admin-key: <ADMIN_KEY>"
```

## 注意事項

- Zoom Live Transcription は **Business / Enterprise プラン以上**が必要
- 会社ポリシーに従い、Slack Bot 導入前に承認申請が必要
- `.env` ファイルは `.gitignore` に含まれているためリポジトリに含まれません