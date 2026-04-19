import ccxt
import numpy as np


def calculate_atr(symbol: str, timeframe: str = "1d", period: int = 14) -> float:
    """Return the ATR for `symbol` using the last `period` candles."""
    exchange = ccxt.binance()
    ohlcv = exchange.fetch_ohlcv(symbol, timeframe, limit=period + 1)
    true_ranges = []
    for i in range(1, len(ohlcv)):
        high = ohlcv[i][2]
        low = ohlcv[i][3]
        prev_close = ohlcv[i - 1][4]
        tr = max(high - low, abs(high - prev_close), abs(low - prev_close))
        true_ranges.append(tr)
    return float(np.mean(true_ranges[-period:]))


def stop_loss_price(entry: float, atr: float, multiplier: float = 2.4) -> float:
    return entry - multiplier * atr


def tp1_price(entry: float, atr: float, stop: float, r_multiple: float = 2.5) -> float:
    risk = entry - stop
    return entry + r_multiple * risk


def tp2_price(entry: float, atr: float, stop: float, r_multiple: float = 4.8) -> float:
    risk = entry - stop
    return entry + r_multiple * risk
