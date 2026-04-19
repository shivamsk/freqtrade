# FreqUI Webserver — Beginner's Guide
## Viewing Phase 1 → Phase 3 Backtest Results

---

## What is FreqUI?

FreqUI is a web-based dashboard that lets you visually explore your backtest results (trades, profits, charts) in a browser. Think of it like a reporting app for your strategy experiments.

Two sections matter right now:
- **Backtesting tab** — load any `.zip` result file and see interactive charts, trade lists, stats
- **Dashboard tab** — shows live bot status (only relevant in Phase 5 dry-run / Phase 6 live)

Since you're reviewing Phases 1–3, you'll use the **Backtesting tab only**.

---

## Step 1 — Start the Webserver

Open your terminal and run these two commands one by one:

```bash
# Activate the Python environment
source /Users/siva/Desktop/trading-2026/freqtrade/.venv/bin/activate

# Start the webserver
freqtrade webserver --config /Users/siva/Desktop/trading-2026/freqtrade/user_data/config-webserver.json
```

You'll see output like:
```
Starting freqtrade webserver...
Starting API Server at 127.0.0.1:8080
```

**Leave this terminal running.** The server stops if you close it.

---

## Step 2 — Open FreqUI in Your Browser

Open any browser and go to:

```
http://localhost:8080
```

Login credentials:
- **Username:** `freqtrader`
- **Password:** `freqtrader`

---

## Step 3 — Navigate to the Backtesting Tab

Once logged in, click **"Backtesting"** in the left sidebar (chart/graph icon).

You'll see a page that says "Load a backtest result" with a file picker button.

---

## Step 4 — Load Your Phase Results

You have 3 key results saved in `user_data/backtest_results/`:

| Phase | File | Strategy | Result |
|-------|------|----------|--------|
| **Phase 1** (baseline) | `backtest-result-2026-04-18_18-07-11.zip` | SampleStrategy | **-81.74%** |
| **Phase 2** (tiered exits) | `backtest-result-2026-04-18_18-59-03.zip` | TieredExitStrategy | **-17.18%** |
| **Phase 3** (optimised) | `backtest-result-2026-04-19_02-42-51.zip` | TieredExitHyperopt | **+86.54%** |

**To load a result:**
1. Click the **"Load backtest"** button
2. Navigate to: `/Users/siva/Desktop/trading-2026/freqtrade/user_data/backtest_results/`
3. Pick the `.zip` file for the phase you want
4. The dashboard populates instantly

---

## Step 5 — What to Look At in FreqUI

### Summary Cards (top of page)

| Card | What it means |
|------|--------------|
| **Total Profit %** | Did the strategy make or lose money overall? |
| **Max Drawdown** | The worst "drop from peak" — how much you'd have lost at the worst point |
| **Total Trades** | How many buy+sell cycles happened |
| **Win Rate** | % of trades that made money |
| **Profit Factor** | Ratio of wins to losses — above 1.0 means more won than lost |

### Profit Chart (middle)
- Line going **up** = your balance growing
- Line going **down** = your balance shrinking
- Zoom in by clicking and dragging on any time period

### Trade List (bottom)
- Every individual trade: entry date, exit date, profit/loss
- Click any trade to see exact entry/exit prices

### Per-Pair Breakdown
- Results split by BTC, ETH, SOL, BNB, AVAX
- Shows which coin contributed most to profits/losses

---

## Step 6 — The Story Across Phases

Load each phase one at a time and compare:

### Phase 1 — SampleStrategy: -81.74%
- Profit chart: steep downward slope
- 1,597 trades across 3 years — noisy, choppy entries
- Low win rate, most trades losing
- This was just a baseline to show how bad a simple RSI strategy performs

### Phase 2 — TieredExitStrategy: -17.18%
- Profit chart: much flatter, less dramatic drops
- Only 154 trades — the 4-hour timeframe filters out noise
- The tiered exit system (selling in 3 chunks instead of all-at-once) protected capital
- Still negative, but massively better than Phase 1

### Phase 3 — TieredExitHyperopt: +86.54% (but overfit)
- Profit chart: nice upward slope overall
- **Zoom into January 2025 onwards** — it goes flat or negative
- This reveals the overfitting problem: strategy learned 2023–2025 bull market rules, then failed in 2025–2026 bear/choppy market
- Max drawdown of **27.24%** = at worst point, you'd be down ~$5,400 from $20,000
- Walk-Forward Efficiency was -182% (target >50%) — confirms overfitting

### Key Takeaway
> Phase 3 looks great on paper but only because it was optimised on a bull market period. The OOS (out-of-sample) result was -0.94%. **This is why Phase 4 needs a regime filter** — only trade when BTC is above its 50-day MA.

---

## IS vs OOS Breakdown (Phase 3)

| Period | Profit | Sharpe | Max DD | Win Rate | Profit Factor |
|--------|--------|--------|--------|----------|---------------|
| IS 2023-04 → 2025-01 | +89.44% | 2.00 | 6.98% | 51.1% | 2.81 |
| OOS 2025-01 → 2026-04 | -0.94% | 0.11 | 27.24% | — | 0.98 |
| Full 3yr (5 coins) | +86.54% | 1.04 | 27.24% | — | 1.53 |

To load just the IS or OOS periods in FreqUI, re-run backtests with `--timerange` (see CLAUDE.md commands).

---

## Step 7 — Stop the Webserver When Done

In the terminal running the server, press:

```
Ctrl + C
```

Or from any other terminal:

```bash
pkill -f "freqtrade webserver"
```

---

## Alternative: Pre-generated HTML Plots (No Server Needed)

If you just want a quick visual without running the server, open these static HTML files directly in your browser:

```bash
open /Users/siva/Desktop/trading-2026/freqtrade/user_data/plot/phase1-sample-strategy.html
open /Users/siva/Desktop/trading-2026/freqtrade/user_data/plot/phase2-tiered-exit.html
open /Users/siva/Desktop/trading-2026/freqtrade/user_data/plot/phase3-hyperopt-full.html
```

These are snapshots — great for a quick look, but FreqUI gives you the interactive trade-by-trade breakdown.

---

## Quick Reference

| Step | Command |
|------|---------|
| Activate venv | `source .venv/bin/activate` |
| Start server | `freqtrade webserver --config user_data/config-webserver.json` |
| Open browser | `http://localhost:8080` |
| Login | `freqtrader` / `freqtrader` |
| Results folder | `user_data/backtest_results/` |
| Stop server | `Ctrl+C` or `pkill -f "freqtrade webserver"` |
