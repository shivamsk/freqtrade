# Telegram Bot Setup Guide

## Step 1: Create the Bot

1. Open Telegram and search for **@BotFather**
2. Start a chat and send: `/newbot`
3. Enter a **name** when prompted, e.g. `My Trading Alerts`
4. Enter a **username** (must end in `bot`), e.g. `siva_trading_bot`
5. BotFather replies with your **BOT_TOKEN**:
   ```
   7412583901:AAFxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```
   Save this — you'll need it in your `.env` file.

---

## Step 2: Get Your Chat ID

1. Search for your new bot in Telegram and **send it any message** (e.g. "hello")
2. Open this URL in your browser (replace `YOUR_BOT_TOKEN`):
   ```
   https://api.telegram.org/botYOUR_BOT_TOKEN/getUpdates
   ```
3. Find the `"id"` field inside `"chat"` in the JSON response:
   ```json
   "chat": { "id": 123456789, ... }
   ```
   That number is your **CHAT_ID**.

---

## Step 3: Test the Bot

```bash
curl -X POST "https://api.telegram.org/botYOUR_BOT_TOKEN/sendMessage" \
  -d chat_id=YOUR_CHAT_ID \
  -d text="Trading bot is alive"
```

A message should appear in your Telegram chat immediately.

---

## Step 4: Store Credentials

Create a `.env` file in `user_data/alert_service/`:

```env
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_CHAT_ID=your_chat_id_here
```

Never commit `.env` to git — it is already covered by `.gitignore`.
