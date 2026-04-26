# Phase 3b — Explained Simply

## The situation in plain English

We built a trading strategy. We tuned it on **2023–2024 data** (a bull market) and it looked great: +89% profit. But when we tested it on **2025–2026 data** (a choppy/bear market) it collapsed: -1% with a 27% drawdown.

**This is called *overfitting*.** Think of it like studying only last year's exam papers — you ace those questions but fail the new exam because you memorized answers instead of learning the subject.

Phase 3b is about making the strategy learn *principles* instead of memorizing a specific market period.

---

## What is WFE (Walk-Forward Efficiency)?

**Short version:** WFE is a scorecard that tells you how honest your strategy's results are.

**How it works:**
1. Split your historical data into chunks
2. On each chunk: tune the strategy on the first part (train), then test on the second part (test)
3. Compare: did performance drop between train and test?

- **WFE = 100%** → the strategy performs *identically* in training and testing (rare, ideal)
- **WFE = 50%** → it loses half its performance on unseen data (acceptable)
- **WFE = 0%** → it makes no money on unseen data
- **WFE = -182%** (our result) → it *loses* money on unseen data. Terrible.

Our target: **above 50%**. We got **-182%**. That's the core problem.

---

## Why more data (2020–2026) instead of just 3 years

Originally we trained on 2023–2026 (3 years). That window was almost entirely a bull market, which is why the strategy failed the moment conditions changed.

**Fix:** extend the training window back to **March 2020** (the COVID crash). This gives us 6 years that cover every major regime:

| Regime | Period |
|--------|--------|
| COVID crash | March 2020 |
| Post-COVID mega-bull | 2020–2021 |
| Crypto winter (FTX, Luna, Celsius blow-ups) | 2022 |
| Bull recovery | 2023–2024 |
| Choppy / bear | 2025–2026 |

**Why not go all the way to 2017?** Because crypto before ~2020 was a structurally different market — tiny market cap, no institutions, no macro correlation. Patterns from that era don't transfer to today. So 2020 is the sweet spot: enough history to cover all regimes, but recent enough that the market structure is comparable to now.

**Pair coverage:**
- BTC/ETH/BNB → full 2020-03 → 2026-04 history
- SOL/AVAX → only exist from mid-2020 onward, so they stay as-is

---

## What are the "params" and why reduce them?

The strategy has 8 knobs (parameters) Hyperopt can tune:

| Knob | What it does |
|------|--------------|
| `ema_fast` | Length of fast moving average (for entry signal) |
| `ema_slow` | Length of slow moving average |
| `rsi_min` | Minimum RSI to enter a trade |
| `rsi_max` | Maximum RSI (avoid overbought entries) |
| `atr_stop_mult` | How wide the initial stop-loss is |
| `atr_trail_mult` | How wide the trailing stop is |
| `tp1_r` | First take-profit level |
| `tp2_r` | Second take-profit level |

**Why fewer knobs = better?** More knobs = more ways to "memorize" the past. Imagine fitting a line through 10 points:
- With 2 parameters (slope + intercept) → you get a sensible line
- With 10 parameters (a wiggly curve) → you can pass through every single point perfectly, but the curve is meaningless for *new* points

Going from 8 → 3-5 knobs forces the strategy to find *real patterns*, not memorize noise.

**Plan:** Lock the boring ones (EMAs, TPs) and only tune the risk controls (stop-loss width, RSI bounds).

---

## What is the "regime filter"?

**Idea:** Don't trade in bad market conditions.

**Rule:** Only take trades when Bitcoin is trading *above* its 50-day average price.

**Why it matters:**
- Above 50-day MA → market is in uptrend → buying pullbacks usually works
- Below 50-day MA → market is in downtrend → buying pullbacks usually gets you run over

The current strategy trades in *all* conditions — that's why it got crushed in 2025. The filter is like saying: "if it's raining, don't go to the beach." Simple, but prevents a lot of bad trades.

---

## Why does the computation take hours?

**Hyperopt = brute-force knob tuning.** Here's what happens under the hood:

1. Hyperopt picks a combination of knob values (e.g. ema_fast=20, ema_slow=50, rsi_min=55…)
2. It runs the *entire backtest* with those values → takes ~15-40 seconds (longer on 6 years of data)
3. It records the profit/Sharpe/drawdown
4. It picks *another* combination and repeats
5. Do this 300 times → **2-3 hours** (slower than before because the window is bigger)

**Walk-forward is worse.** It runs Hyperopt multiple times, once per window:
- With more data we can fit ~10 windows × 2-3 hours each = **6-16 hours of compute**

Your computer is literally replaying years of price history thousands of times. That's the cost of finding good parameters honestly.

**Claude can't speed this up** — it's not a writing/thinking problem, it's a math-crunching problem that needs CPU time.

---

## What Phase 3b actually looks like in practice

**Step 0 (5-10 min, download):**
Extend BTC/ETH/BNB historical data back to **2020-03** using `freqtrade download-data --timerange 20200301-20230419 --prepend`.

**Step 1 (30 min, coding):**
Add a line to the strategy that says: `only buy if BTC is above its 50-day MA`.

**Step 2 (15 min, coding):**
Remove 3-5 of the tunable knobs by setting them to fixed values.

**Step 3 (30 min, coding):**
Update the walk-forward harness to use the full 2020-2026 window and more windows (10-12).

**Step 4 (overnight, computer works):**
Re-run Hyperopt on the full 6 years, then re-run walk-forward.

**Step 5 (next morning, reading results):**
Check the new WFE number.
- If WFE > 50% and OOS Sharpe > 1.0 → celebrate, move to Phase 5
- If not → figure out what else to change, repeat from Step 1

---

## TL;DR

- Our strategy memorized 2023-2024 instead of learning general rules → it failed on 2025 data
- **WFE** = how much of the strategy's performance survives on unseen data (target: >50%, got -182%)
- **Bigger training window (2020-2026)** covers crashes, bulls, bears, and chop — harder to overfit to one regime
- **Fewer knobs + regime filter** forces the strategy to learn real patterns
- Most of the time is the computer running simulations — not you or Claude working
