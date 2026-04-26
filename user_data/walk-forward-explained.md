# Walk-Forward Harness — Explained

## The core idea

Hyperopt just found params that look amazing on **2020-2026 as one big block**. But that's the same trap as Phase 3a — the optimizer saw the answer sheet before taking the test. Walk-forward splits the timeline into chunks and asks: *"Would these params have survived if we'd tuned them in real-time as the market evolved?"*

## How one window works

Each "window" is two adjacent time slices:

```
|---- IS (train) ----|-- OOS (test) --|
      ~9 months          ~3 months
```

- **IS (In-Sample):** Run hyperopt here. Find the best params for this slice only.
- **OOS (Out-of-Sample):** Apply those params to the *next* slice. The optimizer never saw this data.

The OOS result is the honest one. If OOS profit ≈ IS profit, the params generalize. If OOS collapses, the params were overfit to IS noise.

## Why 8-12 windows

One window tells you nothing — it could be luck. You want to see the pattern repeat across different regimes:

```
Window 1:  2020-05 → 2021-02 (train)  |  2021-02 → 2021-05 (test)   ← COVID bounce
Window 2:  2020-08 → 2021-05 (train)  |  2021-05 → 2021-08 (test)   ← 2021 top
Window 3:  2020-11 → 2021-08 (train)  |  2021-08 → 2021-11 (test)   ← pre-bear
...
Window 8:  2023-05 → 2024-02 (train)  |  2024-02 → 2024-05 (test)   ← 2024 bull
Window 10: 2024-11 → 2025-08 (train)  |  2025-08 → 2025-11 (test)   ← 2025 chop
Window 12: 2025-05 → 2026-02 (train)  |  2026-02 → 2026-04 (test)   ← recent
```

Each window rolls forward ~3 months. You get 8-12 independent OOS results covering **every major regime**: COVID, 2021 bull, 2022 bear, 2023 recovery, 2024 bull, 2025 chop.

## WFE (Walk-Forward Efficiency)

The scoring metric:

```
WFE = (average OOS profit) / (average IS profit) × 100%
```

- **WFE = 100%:** OOS is as good as IS. The params generalize perfectly (rare).
- **WFE > 50%:** OOS keeps at least half the IS edge. **This is our bar.** Good enough to paper-trade.
- **WFE < 50%:** The optimizer is finding noise, not signal.
- **WFE < 0%:** OOS *loses money* even when IS was profitable. This is what killed Phase 3a (-182%).

## Compute cost

Each window runs its own 300-epoch hyperopt. 8-12 windows × ~6 min/window = **~1-2 hrs** on this machine.

## What we already have

The old Phase 3a harness is at `user_data/notebooks/walk_forward.py`. It ran 8 windows but on the 3-year dataset and the old strategy. We'd update it to use:
- `TieredExitRegime` strategy
- 2020-05 → 2026-04 window range
- ETH/BNB pair list
- 10-12 windows (more history = more windows)

## TL;DR

Hyperopt on the whole dataset = "studying the exam answers." Walk-forward = "taking 10 practice exams and grading them blind." If the strategy averages >50% of its training performance on unseen data, it's real. Otherwise it's overfit.
