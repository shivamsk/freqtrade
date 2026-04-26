# Phase 3b — Option A vs Option B (Fix BTC before Hyperopt, or not)

## Context

The sanity backtest of `TieredExitRegime` on 2020-05 → 2026-04 (BTC/ETH/BNB) showed:
- ETH: **+54%** ✅
- BNB: **~+0%** (neutral)
- BTC: **-22.56%** ❌
- Overall: +31.83%

BTC is a structural loser on this strategy. We have two paths forward.

---

## The Two Options

### Option A — Fix BTC first, then Hyperopt
1. Remove BTC from the tradeable pair list (keep only ETH/BNB for now)
2. Keep BTC as the regime filter reference (BTC 50-DMA)
3. Run Hyperopt on ETH/BNB only
4. SOL/AVAX get added back in during walk-forward (they only have data from 2023)

**Time cost:** ~5 min config edit + ~2 hrs hyperopt = **~2 hrs total**

### Option B — Hyperopt as-is, then fix BTC only if it fails
1. Run Hyperopt on BTC/ETH/BNB right now
2. If WFE passes → great
3. If WFE fails → fall back to Option A

**Time cost (if it works):** ~2 hrs hyperopt
**Time cost (if it fails):** ~2 hrs wasted hyperopt + ~5 min config + ~2 hrs second hyperopt = **~4 hrs total**

---

## Cost Comparison Table

| Scenario | Time cost |
|----------|-----------|
| Option B succeeds | ~2 hrs |
| Option B fails → fall back to A | **~4 hrs** |
| Option A directly | **~2 hrs** |

Option A is essentially free upfront. The tradeoff isn't "spend 5 min now vs save 5 min later" — it's "spend 5 min now to avoid potentially wasting 2 hours later."

---

## Why Option B is Likely to Fail Specifically

Hyperopt is a **parameter search**, not an oracle. It will find the params that best *compromise* across BTC (-22%), ETH (+54%), and BNB (~0%).

But **compromise ≠ finding a winner.** The real issue is that this strategy's *structure* (EMA crossover + RSI momentum entry) doesn't fit BTC's price behavior — no amount of parameter tuning fixes that.

**Analogy:** Imagine tuning a violin to sound good as both a guitar and a violin. You'll get a worse violin, not a magical hybrid.

---

## What "Fix BTC" Actually Means

BTC has two roles in our system — we're changing only one of them:

| Role | What it does | Option A change |
|------|--------------|-----------------|
| **Trading pair** | We open buy/sell positions on BTC | **Remove** |
| **Regime indicator** | BTC 50-DMA decides whether to trade *any* pair | **Keep** |

We still believe BTC is important. We still use its price to gauge market conditions. We just don't trade it with *this specific* strategy. A different strategy (mean-reversion, long-term hold, etc.) might suit BTC better later.

---

## Recommendation

**Go with Option A** unless you specifically want the learning value of seeing hyperopt fail on a contaminated setup.

The reasoning is simple:
1. We already have strong signal (from the sanity backtest) that BTC is a problem
2. The cost to address it is tiny (~5 min)
3. The downside of *not* addressing it is wasting ~2 hrs of compute

---

## Concrete Change for Option A

**Before:**
```
Hyperopt pairs: BTC/USDT ETH/USDT BNB/USDT
Regime filter uses: BTC 50-DMA
```

**After Option A:**
```
Hyperopt pairs: ETH/USDT BNB/USDT         ← changed
Regime filter uses: BTC 50-DMA            ← unchanged
```

The strategy code doesn't change — only the `--pairs` flag in the hyperopt command.

---

## Commands

### Option A — Hyperopt on ETH/BNB only
```bash
source .venv/bin/activate
freqtrade hyperopt \
  --config user_data/config-backtest.json \
  --strategy TieredExitRegime \
  --strategy-path user_data/strategies \
  --hyperopt-loss SharpeHyperOptLossDaily \
  --spaces buy sell \
  --timerange 20200501-20260418 \
  --pairs ETH/USDT BNB/USDT \
  --epochs 300
```

### Option B — Hyperopt on BTC/ETH/BNB
```bash
source .venv/bin/activate
freqtrade hyperopt \
  --config user_data/config-backtest.json \
  --strategy TieredExitRegime \
  --strategy-path user_data/strategies \
  --hyperopt-loss SharpeHyperOptLossDaily \
  --spaces buy sell \
  --timerange 20200501-20260418 \
  --pairs BTC/USDT ETH/USDT BNB/USDT \
  --epochs 300
```
