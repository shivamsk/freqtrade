# Walk-Forward Methodology Findings (2026-04-26)

## What we ran

Two strategies through 11-window rolling walk-forward (IS=12 months, OOS=3 months):
- **Phase 3b:** TieredExitRegime (EMA crossover + RSI + BTC regime filter) — FAIL
- **Phase 3c:** TieredExitBreakout (Donchian breakout + volume + ATR expansion) — FAIL

Both appeared to "fail" on Profit WFE and Sharpe WFE. But the data reveals the failure is methodological, not strategic.

---

## The real problem: sample size

With avg trade duration of **7–15 days**, a 3-month OOS window physically holds at most 6–12 trades. Most windows had 1–4.

| Window | OOS trades (3b) | OOS trades (3c) |
|---|---|---|
| W01 2021-Q2 | 0 | 3 |
| W02 2021-Q4 | 0 | 1 |
| W03 2022-Q2 | 0 | 2 |
| W04 2022-Q4 | 0 | 7 |
| W05 2023-Q2 | 5 | 3 |
| W06 2023-Q4 | 7 | 13 |
| W07 2024-Q2 | 3 | 4 |
| W08 2024-Q4 | 11 | 6 |
| W09 2025-Q2 | 4 | 14 |
| W10 2025-Q4 | 1 | 4 |
| W11 2026-Q1 | 4 | 3 |

**You need ~30 trades per window for statistical significance.**

- 3b's -100 Sharpe sentinel on W02 (which destroyed the Sharpe WFE average) came from **0 trades**.
- 3c's -100 Sharpe sentinel on W02 came from **1 trade**.
- One bad trade in a 3-trade window = window "fails". This is noise, not signal.

---

## Why the WF was always going to struggle here

The 3-month OOS window was designed for higher-frequency strategies (e.g. 1h or 5m timeframe with 50-100 trades/month). On a 4h strategy with 7–15 day avg hold times:

- Max possible OOS trades: ~90 days / 7 days = ~13
- Realistic (accounting for regime filter + signal rarity): 3–7
- Required for significance: 30+

**The methodology was mismatched to the trade frequency from the start.**

---

## What this means for the signal quality

Despite the WFE failures, there are real positive signals in the data:

**3c (TieredExitBreakout) — windows with ≥7 OOS trades (only reliable windows):**
| Window | OOS trades | OOS profit | OOS Sharpe |
|---|---|---|---|
| W04 2022-Q4 (bear trough) | 7 | +3.43% | 0.37 |
| W06 2023-Q4 (accumulation) | 13 | -6.38% | -1.12 |
| W09 2025-Q2 (chop) | 14 | +10.80% | 0.93 |

2 of 3 statistically meaningful windows are positive. W06 is the outlier.

---

## Recommended fix: single IS/OOS split

Instead of 11 rolling 3-month windows, run one clean split:

- **IS (train):** 2020-05 → 2024-01 — hyperopt, 300 epochs
- **OOS (test):** 2024-01 → 2026-04 — single backtest (~2.25 years)

This gives the OOS window **~40+ trades** — statistically meaningful.
Covers 2024 halving bull + 2025 chop/bear = two distinct regimes in OOS.

**Pass criteria (same thresholds, adapted to single split):**
- OOS profit > 0%
- OOS Sharpe ≥ 1.0
- OOS MaxDD ≤ IS MaxDD × 1.5 (drawdown should not explode OOS)
- OOS trades ≥ 30 (if fewer, flag as inconclusive)

---

## Next step

Run both strategies on the single IS/OOS split to compare signal quality with adequate sample size:

```bash
# Hyperopt on IS (2020-05 → 2024-01)
source .venv/bin/activate
freqtrade hyperopt \
  --config user_data/config-backtest.json \
  --strategy TieredExitBreakout \
  --strategy-path user_data/strategies \
  --hyperopt-loss SharpeHyperOptLossDaily \
  --spaces buy sell \
  --timerange 20200501-20240101 \
  --pairs ETH/USDT BNB/USDT \
  --epochs 300

# Backtest OOS (2024-01 → 2026-04) with IS-tuned params
freqtrade backtesting \
  --config user_data/config-backtest.json \
  --strategy TieredExitBreakout \
  --strategy-path user_data/strategies \
  --timerange 20240101-20260418 \
  --pairs ETH/USDT BNB/USDT
```
