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


class TieredExitRegime(IStrategy):
    """
    Phase 3b — Regime-filtered, reduced-parameter version of TieredExitHyperopt.

    Changes from v1 (TieredExitHyperopt):
    1. Added BTC 50-day MA regime filter — only take entries when BTC is in an uptrend.
    2. Locked ema_fast=20, ema_slow=50 (textbook values) — no longer tuned.
    3. Locked tp1_r=2.5, tp2_r=4.8 (v1 best params) — these were not the fragile knobs.
    4. Hyperopt now tunes only 4 risk-control params: rsi_min, rsi_max, atr_stop_mult, atr_trail_mult.

    Entry:  EMA(20) crosses above EMA(50) + RSI momentum filter + BTC > 50-DMA
    Exits:  33% at 2.5R, 33% at 4.8R, 34% via ATR trailing stop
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
    startup_candle_count = 300  # 50 daily candles = 300 4h candles
    use_exit_signal = False

    # ---- Locked (no longer tuned) ----
    EMA_FAST = 20
    EMA_SLOW = 50
    TP1_R = 2.5
    TP2_R = 4.8
    BTC_REGIME_MA = 50  # 50-day MA on BTC/USDT daily

    # ---- Tunable risk-control params (4 total, down from 8) ----
    rsi_min        = IntParameter(40, 60, default=50, space="buy", optimize=True)
    rsi_max        = IntParameter(60, 80, default=70, space="buy", optimize=True)
    atr_stop_mult  = DecimalParameter(1.5, 3.5, default=2.4, decimals=1, space="sell", optimize=True)
    atr_trail_mult = DecimalParameter(1.5, 4.0, default=3.5, decimals=1, space="sell", optimize=True)

    _trade_info: dict = {}

    # -------------------------------------------------------------------------

    def informative_pairs(self):
        return [("BTC/USDT", self.informative_timeframe)]

    def populate_indicators(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        dataframe[f"ema{self.EMA_FAST}"] = ta.EMA(dataframe, timeperiod=self.EMA_FAST)
        dataframe[f"ema{self.EMA_SLOW}"] = ta.EMA(dataframe, timeperiod=self.EMA_SLOW)
        dataframe["rsi"] = ta.RSI(dataframe, timeperiod=14)
        dataframe["atr"] = ta.ATR(dataframe, timeperiod=14)

        btc_df = self.dp.get_pair_dataframe(pair="BTC/USDT", timeframe=self.informative_timeframe)
        btc_df = btc_df.copy()
        btc_df[f"btc_ma{self.BTC_REGIME_MA}"] = ta.SMA(btc_df, timeperiod=self.BTC_REGIME_MA)
        btc_df["btc_bull"] = (btc_df["close"] > btc_df[f"btc_ma{self.BTC_REGIME_MA}"]).astype(int)

        dataframe = merge_informative_pair(
            dataframe, btc_df, self.timeframe, self.informative_timeframe, ffill=True
        )
        return dataframe

    def populate_entry_trend(self, dataframe: DataFrame, metadata: dict) -> DataFrame:
        fast_col = f"ema{self.EMA_FAST}"
        slow_col = f"ema{self.EMA_SLOW}"
        btc_bull_col = f"btc_bull_{self.informative_timeframe}"

        dataframe.loc[
            (
                (dataframe[fast_col] > dataframe[slow_col]) &
                (dataframe[fast_col].shift(1) <= dataframe[slow_col].shift(1)) &
                (dataframe["rsi"] > self.rsi_min.value) &
                (dataframe["rsi"] < self.rsi_max.value) &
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
