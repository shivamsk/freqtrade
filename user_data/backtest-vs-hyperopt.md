# Backtest vs Hyperopt — Explained Simply

## Cooking Analogy

| Term | What it does | Time |
|------|--------------|------|
| **Backtest** | Cook the recipe *once* with specific ingredient amounts. Taste it. | ~30 sec to 1 min |
| **Hyperopt** | Cook the recipe *300 times* with different ingredient amounts each time. Find the version that tastes best. | 1-2 hours |

---

## In Trading Terms

### Backtest (single run)
You say: *"Use RSI 50, EMA 20/50, stop at 2.4x ATR"*

→ Computer replays 6 years of BTC/ETH/BNB prices
→ Tells you: *"You'd have made 31% with these numbers"*

**One answer. Fast.**

### Hyperopt (hundreds of runs)
You say: *"Try RSI between 40-60, EMA between 10-30/30-80, stop between 1.5-3.5x ATR"*

→ Computer picks a combination (e.g., RSI 47, EMA 15/62, stop 2.1x ATR) and runs a backtest
→ Records the result
→ Picks a *different* combination and runs another backtest
→ Does this 300 times
→ Tells you: *"Out of 300 combos, RSI 52 / EMA 27/56 / stop 2.4x ATR gave the best results"*

**Many answers. Slow.**

---

## Why "Sanity" Backtest Specifically?

Before spending 1-2 hours on hyperopt, we do *one quick backtest* with default numbers to check:

- ✅ Does the strategy actually run without errors?
- ✅ Does it generate trades?
- ✅ Are the results *roughly* sensible? (not 10,000% profit, not 100% loss, no crashes)

If the sanity backtest shows something weird (like BTC losing -22%), we investigate *before* wasting 1-2 hours letting hyperopt search inside a broken strategy.

**Think of it as:** checking that your oven turns on before starting a 2-hour recipe.

---

## How They Connect

```
1. Write strategy code
   ↓
2. Sanity backtest (1 min)
   ↓
3. Something weird? → Fix it. Re-run sanity. Loop.
   ↓
4. Sanity looks OK → Run Hyperopt (1-2 hours)
   ↓
5. Hyperopt finds best params
   ↓
6. Walk-forward validation (4-16 hours) ← checks if params actually generalize
   ↓
7. If WFE > 50% → Phase 5 (paper trading)
```

---

## Commands Reference

### Sanity Backtest
```bash
source .venv/bin/activate
freqtrade backtesting \
  --config user_data/config-backtest.json \
  --strategy TieredExitRegime \
  --strategy-path user_data/strategies \
  --timerange 20200501-20260418 \
  --pairs ETH/USDT BNB/USDT
```

### Hyperopt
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

---

## Related Concepts

- **WFE (Walk-Forward Efficiency)** — see `phase3b-explained.md`. Measures how much of the hyperopt-optimized performance survives on unseen data. Our target: >50%.
- **Overfitting** — when hyperopt finds params that worked great on the past but fail on new data. The reason we need walk-forward validation, not just hyperopt.
