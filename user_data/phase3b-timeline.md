# Phase 3b — Timeline & Effort Estimate

## Summary
The code changes are 2-3 hours with Claude's help. The bottleneck is compute time (Hyperopt + walk-forward) and — more importantly — **iteration**, because overfitting fixes rarely pass on the first try.

---

## Active Coding (with Claude) — ~2-3 hours

| Task | Estimated time |
|------|----------------|
| Add BTC regime filter (only trade when BTC > 50 DMA) | 20 min |
| Drop / re-scope hyperopt params (8 → 3-5) | 15 min |
| Adjust walk-forward harness if needed | 30 min |
| Analyze results + iterate on findings | 1-2 hours |

---

## Compute (no Claude speedup — you wait) — 4-16 hours

| Task | Estimated time |
|------|----------------|
| Hyperopt 300 epochs on full 3yr | 1-2 hours on Mac |
| Walk-forward harness with re-optimisation (8 × hyperopt) | 4-8 hours |
| Plot + analyze output | fast |

---

## Realistic Calendar Scenarios

| Scenario | Calendar time |
|----------|---------------|
| First fix passes WFE > 50% | **1 focused session + overnight compute** (~half day active) |
| Need 2-3 iterations (regime filter alone isn't enough, try different params) | **2-3 days** calendar |
| Strategy fundamentally can't pass WFE (architecture change needed) | **Weeks** — honest answer would be "switch to a different strategy" |

---

## Recommended Approach

Don't budget 1-2 days upfront. Instead:

1. **Afternoon session 1:** code changes + kick off Hyperopt + walk-forward
2. **Overnight:** let compute run
3. **Next morning:** check results
4. **If WFE ≥ 50% and OOS Sharpe ≥ 1.0:** proceed to Phase 5 (paper trading)
5. **If not:** iterate on the fix (different filter logic, different param scope)

---

## Success Criteria (Phase 3b exit conditions)

Both must be true before moving to Phase 5:
- Walk-Forward Efficiency (WFE) > 50%
- OOS Sharpe ratio > 1.0

Until then, treat the strategy as NOT production-ready.
