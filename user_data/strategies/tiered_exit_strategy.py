# pragma pylint: disable=missing-docstring, invalid-name
# isort: skip_file
import numpy as np
import talib.abstract as ta
from datetime import datetime
from pandas import DataFrame
from typing import Optional

from freqtrade.strategy import IStrategy, Trade


class TieredExitStrategy(IStrategy):
    """
    Tiered exit strategy implementing the 3-tier take-profit system with
    ATR-based initial stop and trailing stop from strategy-report.md.

    Entry:  EMA(20) crosses above EMA(50) + RSI(14) between 50-70
    Exit:   33% at 2R, 33% at 4R, remaining 34% via ATR trailing stop
    Stop:   2.0 * ATR(14) below entry → breakeven at TP1 → TP1 price at TP2
    """

    INTERFACE_VERSION = 3
    can_short = False

    # 4H aligns with report: "4H chart, ATR period 14, multiplier 2.5-3.0, swing trades"
    timeframe = "4h"

    # Safety net only — custom_stoploss manages everything
    stoploss = -0.20
    use_custom_stoploss = True

    # Disable ROI exits — tiered exits handle everything
    minimal_roi = {"0": 10}

    # Required for partial exits (TP1, TP2)
    position_adjustment_enable = True

    process_only_new_candles = True
    startup_candle_count = 50
    use_exit_signal = False

    # --- ATR / R-multiple parameters (hyperoptable in Phase 3) ---
    atr_period = 14
    atr_stop_mult = 2.0    # initial stop: entry - atr_stop_mult * ATR
    atr_trail_mult = 2.5   # TP3 trail: highest_close - atr_trail_mult * ATR
    tp1_r = 2.0            # exit 33% at 2R
    tp2_r = 4.0            # exit 33% at 4R; remaining 34% rides trail

    # Per-trade state keyed by trade.open_date_utc
    _trade_info: dict = {}

    # -------------------------------------------------------------------------
    # Indicators
    # -------------------------------------------------------------------------

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe["ema20"] = ta.EMA(dataframe, timeperiod=20)
        dataframe["ema50"] = ta.EMA(dataframe, timeperiod=50)
        dataframe["rsi"]   = ta.RSI(dataframe, timeperiod=14)
        dataframe["atr"]   = ta.ATR(dataframe, timeperiod=self.atr_period)
        return dataframe

    # -------------------------------------------------------------------------
    # Entry / Exit signals
    # -------------------------------------------------------------------------

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe.loc[
            (
                (dataframe["ema20"] > dataframe["ema50"]) &
                (dataframe["ema20"].shift(1) <= dataframe["ema50"].shift(1)) &
                (dataframe["rsi"] > 50) &
                (dataframe["rsi"] < 70) &
                (dataframe["volume"] > 0)
            ),
            "enter_long",
        ] = 1
        return dataframe

    def populate_exit_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        # use_exit_signal=False so this column is ignored; exits are fully custom
        dataframe["exit_long"] = 0
        return dataframe

    # -------------------------------------------------------------------------
    # Trade state initialisation
    # -------------------------------------------------------------------------

    def _init_trade(self, trade: Trade, dataframe: DataFrame) -> None:
        key = trade.open_date_utc
        if key in self._trade_info:
            return

        entry_rows = dataframe[dataframe["date"] <= trade.open_date_utc]
        if entry_rows.empty:
            return

        atr = entry_rows.iloc[-1]["atr"]
        initial_stop = trade.open_rate - self.atr_stop_mult * atr
        r1 = trade.open_rate - initial_stop  # 1R in USDT

        self._trade_info[key] = {
            "initial_stop":    initial_stop,
            "r1":              r1,
            "tp1_price":       trade.open_rate + self.tp1_r * r1,
            "tp2_price":       trade.open_rate + self.tp2_r * r1,
            "original_stake":  trade.stake_amount,
            "highest":         trade.open_rate,
            "tp1_hit":         False,
            "tp2_hit":         False,
        }

    # -------------------------------------------------------------------------
    # Custom stoploss — handles all stop movement logic
    # -------------------------------------------------------------------------

    def custom_stoploss(
        self,
        pair: str,
        trade: Trade,
        current_time: datetime,
        current_rate: float,
        current_profit: float,
        after_fill: bool,
        **kwargs,
    ) -> float:
        dataframe, _ = self.dp.get_analyzed_dataframe(pair, self.timeframe)
        if dataframe.empty:
            return self.stoploss

        self._init_trade(trade, dataframe)

        key = trade.open_date_utc
        if key not in self._trade_info:
            return self.stoploss

        info = self._trade_info[key]

        # Track highest close since entry (ratchets stop upward)
        if current_rate > info["highest"]:
            info["highest"] = current_rate

        current_atr = dataframe.iloc[-1]["atr"]

        # ATR trailing stop — active from TP1 onwards
        atr_trail_price = info["highest"] - self.atr_trail_mult * current_atr

        # ----- Stop level based on milestone -----
        if current_rate >= info["tp2_price"] or info["tp2_hit"]:
            info["tp2_hit"] = True
            info["tp1_hit"] = True
            # Floor: TP1 price; tightens via ATR trail above that
            stop_price = max(info["tp1_price"], atr_trail_price)

        elif current_rate >= info["tp1_price"] or info["tp1_hit"]:
            info["tp1_hit"] = True
            # Floor: breakeven; tightens via ATR trail above that
            stop_price = max(trade.open_rate, atr_trail_price)

        else:
            # Before TP1: fixed ATR stop, no trailing
            stop_price = info["initial_stop"]

        # Freqtrade expects a fraction relative to current_rate, always negative
        relative = (stop_price / current_rate) - 1
        return max(relative, -0.99)

    # -------------------------------------------------------------------------
    # Partial exits — TP1 (33%) and TP2 (33%), leaving 34% for ATR trail
    # -------------------------------------------------------------------------

    def adjust_trade_position(
        self,
        trade: Trade,
        current_time: datetime,
        current_rate: float,
        current_profit: float,
        min_stake: Optional[float],
        max_stake: float,
        current_entry_rate: float,
        current_exit_rate: float,
        current_entry_profit: float,
        current_exit_profit: float,
        **kwargs,
    ):
        key = trade.open_date_utc
        if key not in self._trade_info:
            return None

        info = self._trade_info[key]
        filled_exits = trade.nr_of_successful_exits
        original_stake = info["original_stake"]

        # TP1: exit 33% of original position
        if (
            not info["tp1_hit"]
            and filled_exits == 0
            and current_rate >= info["tp1_price"]
        ):
            info["tp1_hit"] = True
            exit_stake = original_stake * 0.33
            if min_stake and exit_stake < min_stake:
                return None
            return -exit_stake, "tp1_2R"

        # TP2: exit another 33% of original position
        if (
            not info["tp2_hit"]
            and filled_exits == 1
            and current_rate >= info["tp2_price"]
        ):
            info["tp2_hit"] = True
            exit_stake = original_stake * 0.33
            if min_stake and exit_stake < min_stake:
                return None
            return -exit_stake, "tp2_4R"

        return None

    # -------------------------------------------------------------------------
    # Cleanup on full trade close
    # -------------------------------------------------------------------------

    def confirm_trade_exit(
        self,
        pair: str,
        trade: Trade,
        order_type: str,
        amount: float,
        rate: float,
        time_in_force: str,
        exit_reason: str,
        current_time: datetime,
        **kwargs,
    ) -> bool:
        remaining = trade.amount - amount
        if remaining <= trade.amount * 0.01:
            self._trade_info.pop(trade.open_date_utc, None)
        return True
