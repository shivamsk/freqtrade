import asyncio
import json
import logging
import websockets
from config import SYMBOLS

logger = logging.getLogger(__name__)

WS_URL = "wss://stream.binance.com:9443/stream?streams=" + "/".join(
    f"{s.lower()}@ticker" for s in SYMBOLS
)


async def price_stream(on_price):
    """Connect to Binance WebSocket and call on_price(symbol, price) for each tick."""
    while True:
        try:
            async with websockets.connect(WS_URL, ping_interval=20) as ws:
                logger.info("WebSocket connected")
                async for raw in ws:
                    msg = json.loads(raw)
                    data = msg.get("data", {})
                    symbol = data.get("s")
                    price = data.get("c")
                    if symbol and price:
                        await on_price(symbol, float(price))
        except Exception as e:
            logger.warning(f"WebSocket disconnected: {e} — reconnecting in 5s")
            await asyncio.sleep(5)
