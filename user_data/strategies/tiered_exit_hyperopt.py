# pragma pylint: disable=missing-docstring, invalid-name
# isort: skip_file
import talib.abstract as ta
from datetime import datetime
from pandas import DataFrame
from typing import Optional

from freqtrade.strategy import (
    IStrategy,
    Trade,
    IntParameter,
    DecimalParameter,
)


class TieredExitHyperopt(IStrategy):
    """
    Phase 3 — TieredExitStrategy with Hyperopt-tunable parameters.
    Identical logic to TieredExitStrategy; parameters promoted to
    IntParameter / DecimalParameter so Hyperopt can search them.

    Entry:  EMA(fast) crosses above EMA(slow) + RSI momentum filter
    Exits:  33% at tp1_r*R, 33% at tp2_r*R, 34% via ATR trailing stop
    Stop:   atr_stop_mult*ATR initial → breakeven at TP1 → TP1 price at TP2
    """

    INTERFACE_VERSION = 3
    can_short = False

    timeframe = "4h"

    stoploss = -0.20
    use_custom_stoploss = True
    minimal_roi = {"0": 10}

    position_adjustment_enable = True
    process_only_new_candles = True
    startup_candle_count = 60
    use_exit_signal = False

    # ---- Entry parameters ----
    ema_fast = IntParameter(10, 30, default=20, space="buy", optimize=True)
    ema_slow = IntParameter(30, 80, default=50, space="buy", optimize=True)
    rsi_min  = IntParameter(40, 60, default=50, space="buy", optimize=True)
    rsi_max  = IntParameter(60, 80, default=70, space="buy", optimize=True)

    # ---- Exit / stop parameters ----
    atr_stop_mult  = DecimalParameter(1.5, 3.5, default=2.0, decimals=1, space="sell", optimize=True)
    atr_trail_mult = DecimalParameter(1.5, 4.0, default=2.5, decimals=1, space="sell", optimize=True)
    tp1_r          = DecimalParameter(1.5, 3.0, default=2.0, decimals=1, space="sell", optimize=True)
    tp2_r          = DecimalParameter(3.0, 6.0, default=4.0, decimals=1, space="sell", optimize=True)

    _trade_info: dict = {}

    # -------------------------------------------------------------------------

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        for period in range(10, 81):
            dataframe[f"ema{period}"] = ta.EMA(dataframe, timeperiod=period)
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=14)
        dataframe["atr"] = ta.ATR(dataframe, timeperiod=14)
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        fast = self.ema_fast.value
        slow = self.ema_slow.value
        if fast >= slow:
            dataframe["enter_long"] = 0
            return dataframe

        dataframe.loc[
            (
                (dataframe[f"ema{fast}"] > dataframe[f"ema{slow}"]) &
                (dataframe[f"ema{fast}"].shift(1) <= dataframe[f"ema{slow}"].shift(1)) &
                (dataframe["rsi"] > self.rsi_min.value) &
                (dataframe["rsi"] < self.rsi_max.value) &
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
            "tp1_price":      trade.open_rate + self.tp1_r.value * r1,
            "tp2_price":      trade.open_rate + self.tp2_r.value * r1,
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
        if self.tp2_r.value <= self.tp1_r.value:
            return None
        filled_exits = trade.nr_of_successful_exits
        orig_stake   = info["original_stake"]
        if not info["tp1_hit"] and filled_exits == 0 and current_rate >= info["tp1_price"]:
            info["tp1_hit"] = True
            exit_stake = orig_stake * 0.33
            if min_stake and exit_stake < min_stake:
                return None
            return -exit_stake, "tp1_2R"
        if not info["tp2_hit"] and filled_exits == 1 and current_rate >= info["tp2_price"]:
            info["tp2_hit"] = True
            exit_stake = orig_stake * 0.33
            if min_stake and exit_stake < min_stake:
                return None
            return -exit_stake, "tp2_4R"
        return None

    def confirm_trade_exit(
        self, pair, trade, order_type, amount, rate, time_in_force, exit_reason, current_time, **kwargs
    ) -> bool:
        if trade.amount - amount <= trade.amount * 0.01:
            self._trade_info.pop(trade.open_date_utc, None)
        return True
