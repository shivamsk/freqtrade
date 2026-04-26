# pragma pylint: disable=missing-docstring, invalid-name
# isort: skip_file
import talib.abstract as ta
from pandas import DataFrame

from freqtrade.strategy import (
    IStrategy,
    Trade,
    IntParameter,
    DecimalParameter,
    merge_informative_pair,
)


class TieredExitBreakout(IStrategy):
    """
    Phase 3c — Donchian breakout entry replacing the EMA-crossover + RSI signal
    that failed walk-forward in Phase 3b.

    Changes from TieredExitRegime:
    - Entry: close breaks above prior N-bar high (Donchian) with volume and
      volatility expansion confirmation. No more EMA cross / RSI band.
    - Tunables swap: rsi_min/rsi_max → donchian_period/volume_mult.
      atr_stop_mult/atr_trail_mult retained (ranges unchanged).
    - Kept: BTC 50-DMA regime filter, tiered exit framework (33/33/34 at
      2.5R / 4.8R / ATR trail), 4h timeframe.

    Thesis: breakouts out of consolidation are a different edge than pullback
    entries in uptrends. Lower win rate, better R:R — fits tiered exits better.
    """

    INTERFACE_VERSION = 3
    can_short = False

    timeframe = "4h"
    informative_timeframe = "1d"

    stoploss = -0.20
    use_custom_stoploss = True
    minimal_roi = {"0": 10}

    position_adjustment_enable = True
    process_only_new_candles = True
    startup_candle_count = 300
    use_exit_signal = False

    # ---- Locked ----
    TP1_R = 2.5
    TP2_R = 4.8
    BTC_REGIME_MA = 50
    ATR_EXPANSION_LOOKBACK = 50  # ATR must exceed its 50-bar mean (vol expansion)

    # ---- Tunable (4 total, same budget as Phase 3b) ----
    donchian_period = IntParameter(15, 30, default=20, space="buy", optimize=True)
    volume_mult     = DecimalParameter(1.2, 2.0, default=1.5, decimals=1, space="buy", optimize=True)
    atr_stop_mult   = DecimalParameter(2.0, 3.5, default=2.5, decimals=1, space="sell", optimize=True)
    atr_trail_mult  = DecimalParameter(2.5, 4.5, default=3.5, decimals=1, space="sell", optimize=True)

    _trade_info: dict = {}

    # -------------------------------------------------------------------------

    def informative_pairs(self):
        return [("BTC/USDT", self.informative_timeframe)]

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["atr"] = ta.ATR(dataframe, timeperiod=14)
        dataframe["atr_ma"] = dataframe["atr"].rolling(self.ATR_EXPANSION_LOOKBACK).mean()
        dataframe["volume_ma"] = dataframe["volume"].rolling(20).mean()

        # Precompute Donchian high for every candidate period. Using prior-bar
        # high (shift(1)) so the breakout is evaluated against a closed window.
        for p in range(self.donchian_period.low, self.donchian_period.high + 1):
            dataframe[f"donchian_high_{p}"] = dataframe["close"].rolling(p).max().shift(1)

        btc_df = self.dp.get_pair_dataframe(pair="BTC/USDT", timeframe=self.informative_timeframe)
        btc_df = btc_df.copy()
        btc_df[f"btc_ma{self.BTC_REGIME_MA}"] = ta.SMA(btc_df, timeperiod=self.BTC_REGIME_MA)
        btc_df["btc_bull"] = (btc_df["close"] > btc_df[f"btc_ma{self.BTC_REGIME_MA}"]).astype(int)

        dataframe = merge_informative_pair(
            dataframe, btc_df, self.timeframe, self.informative_timeframe, ffill=True
        )
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        donchian_col = f"donchian_high_{self.donchian_period.value}"
        btc_bull_col = f"btc_bull_{self.informative_timeframe}"

        dataframe.loc[
            (
                (dataframe["close"] > dataframe[donchian_col]) &
                (dataframe["volume"] > self.volume_mult.value * dataframe["volume_ma"]) &
                (dataframe["atr"] > dataframe["atr_ma"]) &
                (dataframe[btc_bull_col] == 1) &
                (dataframe["volume"] > 0)
            ),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["exit_long"] = 0
        return dataframe

    # -------------------------------------------------------------------------

    def _init_trade(self, trade: Trade, dataframe: DataFrame) -> None:
        key = trade.open_date_utc
        if key in self._trade_info:
            return
        entry_rows = dataframe[dataframe["date"] <= trade.open_date_utc]
        if entry_rows.empty:
            return
        atr = entry_rows.iloc[-1]["atr"]
        initial_stop = trade.open_rate - self.atr_stop_mult.value * atr
        r1 = trade.open_rate - initial_stop
        self._trade_info[key] = {
            "initial_stop":   initial_stop,
            "r1":             r1,
            "tp1_price":      trade.open_rate + self.TP1_R * r1,
            "tp2_price":      trade.open_rate + self.TP2_R * r1,
            "original_stake": trade.stake_amount,
            "highest":        trade.open_rate,
            "tp1_hit":        False,
            "tp2_hit":        False,
        }

    def custom_stoploss(
        self, pair, trade, current_time, current_rate, current_profit, after_fill, **kwargs
    ) -> float:
        dataframe, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if dataframe.empty:
            return self.stoploss
        self._init_trade(trade, dataframe)
        key = trade.open_date_utc
        if key not in self._trade_info:
            return self.stoploss
        info = self._trade_info[key]
        if current_rate > info["highest"]:
            info["highest"] = current_rate
        current_atr     = dataframe.iloc[-1]["atr"]
        atr_trail_price = info["highest"] - self.atr_trail_mult.value * current_atr
        if current_rate >= info["tp2_price"] or info["tp2_hit"]:
            info["tp2_hit"] = True
            info["tp1_hit"] = True
            stop_price = max(info["tp1_price"], atr_trail_price)
        elif current_rate >= info["tp1_price"] or info["tp1_hit"]:
            info["tp1_hit"] = True
            stop_price = max(trade.open_rate, atr_trail_price)
        else:
            stop_price = info["initial_stop"]
        return max((stop_price / current_rate) - 1, -0.99)

    def adjust_trade_position(
        self, trade, current_time, current_rate, current_profit,
        min_stake, max_stake, current_entry_rate, current_exit_rate,
        current_entry_profit, current_exit_profit, **kwargs
    ):
        key = trade.open_date_utc
        if key not in self._trade_info:
            return None
        info = self._trade_info[key]
        filled_exits = trade.nr_of_successful_exits
        orig_stake   = info["original_stake"]
        if not info["tp1_hit"] and filled_exits == 0 and current_rate >= info["tp1_price"]:
            info["tp1_hit"] = True
            exit_stake = orig_stake * 0.33
            if min_stake and exit_stake < min_stake:
                return None
            return -exit_stake, "tp1_2.5R"
        if not info["tp2_hit"] and filled_exits == 1 and current_rate >= info["tp2_price"]:
            info["tp2_hit"] = True
            exit_stake = orig_stake * 0.33
            if min_stake and exit_stake < min_stake:
                return None
            return -exit_stake, "tp2_4.8R"
        return None

    def confirm_trade_exit(
        self, pair, trade, order_type, amount, rate, time_in_force, exit_reason, current_time, **kwargs
    ) -> bool:
        if trade.amount - amount <= trade.amount * 0.01:
            self._trade_info.pop(trade.open_date_utc, None)
        return True
