# Walk-Forward Regime — How to Run It in the Background

The script: [`user_data/notebooks/walk_forward_regime.py`](notebooks/walk_forward_regime.py)

---

## What it does

- **11 windows** across 2020-05 → 2026-04 (covers 2021 top, 2022 bear, 2023 recovery, 2024 bull, 2025 chop)
- Each window: 12-month IS hyperopt (300 epochs) → backtest on next 3-month OOS slice
- **Passes if Profit WFE > 50% AND OOS Sharpe > 1.0**
- Backs up your current `tiered_exit_regime.json` before starting, restores it after
- Per-window params snapshotted to `user_data/wf_params/w01_*.json` etc.
- Final JSON summary at `user_data/wf_regime_summary.json`

## Compute estimate

11 windows × (~3 min hyperopt + 2 backtests) ≈ **45–90 min total**.

---

## Run it in your terminal (survives sleep)

Open Terminal, `cd` to the repo, then:

```bash
cd /Users/siva/Desktop/trading-2026/freqtrade
source .venv/bin/activate

caffeinate -i nohup python user_data/notebooks/walk_forward_regime.py \
  > user_data/walk_forward_regime.log 2>&1 &

echo "PID: $!  →  tail -f user_data/walk_forward_regime.log"
```

### Breakdown

- `caffeinate -i` — prevents idle sleep (the `-i` flag means "prevent idle system sleep"; lid-close sleep still happens, so leave lid open OR plug in + use `caffeinate -s` instead to prevent that too)
- `nohup` — survives terminal close
- `&` — runs in background, frees your prompt
- `$!` — prints the PID so you can check/kill it later

---

## Monitor it

```bash
# Live tail (Ctrl-C to stop watching, job keeps running)
tail -f user_data/walk_forward_regime.log

# Check it's alive
ps -p <PID>

# Kill if needed
kill <PID>
```

## When done

When the log shows `Summary saved to ...`, come back to Claude and ask to analyze the results.

---

## Sleep safety

If you need the laptop closed, use `caffeinate -dims` instead of `-i` — that prevents display + idle + system sleep. Or keep the lid open on charger.

| Flag | Prevents |
|------|----------|
| `-i` | Idle sleep |
| `-d` | Display sleep |
| `-m` | Disk sleep |
| `-s` | System sleep while on AC power |
| `-dims` | All of the above (use if lid must close) |

---

## Old vs New walk-forward scripts

| | Old `walk_forward.py` | New `walk_forward_regime.py` |
|---|---|---|
| Strategy | `TieredExitHyperopt` (overfit v1) | `TieredExitRegime` (v2, regime-filtered) |
| Windows | 8 (all in 2025-2026 OOS only) | 11 (span full 2020-2026) |
| Params | Fixed — one set reused everywhere | **Re-hyperopt per window** (true walk-forward) |
| IS data | 2023-04 → 2025-01 (single fit) | Rolling 12-month IS per window |
| Compute | ~5 min (just backtests) | ~45-90 min (hyperopt × 11) |

The old one was the lighter test that **failed (-182% WFE)**. The new one is the rigorous methodology Phase 3b calls for.

---

## Output artifacts produced

| Path | Purpose |
|------|---------|
| `user_data/walk_forward_regime.log` | Live log (tail it) |
| `user_data/wf_regime_summary.json` | Final per-window + aggregate metrics |
| `user_data/wf_params/w01_*.json` … `w11_*.json` | Tuned params per window |
| `user_data/hyperopt_results/*.fthypt` | Full hyperopt search history per window |
| `user_data/backtest_results/*.zip` | All per-window backtests (IS + OOS) |
| `user_data/strategies/tiered_exit_regime.json.bak` | Backup of pre-run params (auto-restored at end) |

---

## Pass / fail criteria

| Metric | Target | Why |
|--------|--------|-----|
| Profit WFE | > 50% | OOS retains at least half the IS edge — signals real generalization |
| Sharpe WFE | > 50% | Risk-adjusted return generalizes too |
| Avg OOS Sharpe | ≥ 1.0 | Absolute floor — a strategy with Sharpe < 1 isn't worth deploying |

All three must pass to unblock **Phase 5 (paper trading)**. Otherwise we iterate on the strategy structure — not just re-tune params.
