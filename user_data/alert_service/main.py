import asyncio
import logging
from datetime import datetime

from alert_engine import AlertEngine
from db import init_db, load_active_alerts
from price_feed import price_stream
from telegram_bot import send_message

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
)
logger = logging.getLogger(__name__)

engine = AlertEngine()


async def on_price(symbol: str, price: float):
    messages = engine.check(symbol, price)
    for msg in messages:
        logger.info(f"ALERT FIRED: {msg}")
        await send_message(msg)


async def daily_summary():
    """Send a daily alive-ping at 08:00 UTC."""
    while True:
        now = datetime.utcnow()
        seconds_until_8am = ((8 - now.hour) % 24) * 3600 - now.minute * 60 - now.second
        if seconds_until_8am <= 0:
            seconds_until_8am += 86400
        await asyncio.sleep(seconds_until_8am)
        active = load_active_alerts()
        await send_message(
            f"*Daily Summary* — {datetime.utcnow().strftime('%Y-%m-%d')}\n"
            f"Active alerts: {len(active)}\n"
            f"Bot is running."
        )


async def main():
    init_db()
    alerts = load_active_alerts()
    engine.load(alerts)
    logger.info(f"Loaded {len(alerts)} active alerts")
    await send_message("*Alert service started* — monitoring BTC, ETH, SOL, BNB, AVAX")
    await asyncio.gather(
        price_stream(on_price),
        daily_summary(),
    )


if __name__ == "__main__":
    asyncio.run(main())
