"""
Walk-forward validation for TieredExitBreakout (Phase 3c).

Rolling re-optimization across the 2020-05 → 2026-04 span:
  For each window i:
    1. Hyperopt (300 epochs) on IS window (12 months)
    2. Extract the freshly-tuned params
    3. Backtest on OOS window (next 3 months)
    4. Record IS profit/sharpe + OOS profit/sharpe

Final output:
    - Per-window table
    - Avg OOS profit / avg IS profit = Profit WFE
    - Avg OOS sharpe / avg IS sharpe = Sharpe WFE
    - PASS if both WFE > 50% AND avg OOS sharpe > 1.0

~1-2 hrs compute. Pairs: ETH/USDT + BNB/USDT.
BTC/USDT is used as the regime filter (informative pair) but not traded.
"""
import subprocess, json, zipfile, os, shutil, sys, time
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).parents[2]
RESULTS_DIR = ROOT / "user_data" / "backtest_results"
HYPEROPT_DIR = ROOT / "user_data" / "hyperopt_results"
PARAMS_FILE = ROOT / "user_data" / "strategies" / "tiered_exit_breakout.json"
PARAMS_BACKUP = ROOT / "user_data" / "strategies" / "tiered_exit_breakout.json.bak"
WF_PARAMS_DIR = ROOT / "user_data" / "wf_params_breakout"  # per-window param snapshots

CONFIG = str(ROOT / "user_data" / "config-backtest.json")
STRATEGY = "TieredExitBreakout"
STRAT_PATH = str(ROOT / "user_data" / "strategies")
PAIRS = ["ETH/USDT", "BNB/USDT"]
EPOCHS = 300
LOSS = "SharpeHyperOptLossDaily"

# IS: 12 months, OOS: next 3 months. Step: 6 months.
# 11 windows spanning 2020-05 → 2026-04.
WINDOWS = [
    # (is_start, is_end, oos_start, oos_end, label)
    ("20200501", "20210501", "20210501", "20210801", "W01 2021-Q2 (top of 2021 bull)"),
    ("20201101", "20211101", "20211101", "20220201", "W02 2021-Q4 (pre-bear)"),
    ("20210501", "20220501", "20220501", "20220801", "W03 2022-Q2 (bear onset)"),
    ("20211101", "20221101", "20221101", "20230201", "W04 2022-Q4 (bear trough)"),
    ("20220501", "20230501", "20230501", "20230801", "W05 2023-Q2 (recovery)"),
    ("20221101", "20231101", "20231101", "20240201", "W06 2023-Q4 (accumulation)"),
    ("20230501", "20240501", "20240501", "20240801", "W07 2024-Q2 (halving bull)"),
    ("20231101", "20241101", "20241101", "20250201", "W08 2024-Q4 (late bull)"),
    ("20240501", "20250501", "20250501", "20250801", "W09 2025-Q2 (chop)"),
    ("20241101", "20251101", "20251101", "20260201", "W10 2025-Q4 (chop)"),
    ("20250501", "20260201", "20260201", "20260418", "W11 2026-Q1 (recent)"),
]


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    """Run a command, let its output stream to our stdout/stderr (for live tee'ing)."""
    return subprocess.run(cmd, cwd=ROOT)


def most_recent_meta() -> Path | None:
    metas = sorted(RESULTS_DIR.glob("*.meta.json"), key=os.path.getmtime)
    return metas[-1] if metas else None


def parse_backtest_result(meta: Path) -> dict:
    zip_path = meta.with_suffix("").with_suffix(".zip")
    if not zip_path.exists():
        return {}
    with zipfile.ZipFile(zip_path) as zf:
        names = [n for n in zf.namelist() if n.endswith(".json") and "meta" not in n]
        if not names:
            return {}
        with zf.open(names[0]) as jf:
            full = json.load(jf)
    strat = full.get("strategy", {})
    key = next(iter(strat), None)
    if not key:
        return {}
    s = strat[key]
    return {
        "profit_pct":    round(s.get("profit_total", 0) * 100, 2),
        "sharpe":        round(s.get("sharpe", 0), 3),
        "sortino":       round(s.get("sortino", 0), 3),
        "max_drawdown":  round(s.get("max_drawdown_account", 0) * 100, 2),
        "profit_factor": round(s.get("profit_factor", 0), 2),
        "trades":        s.get("total_trades", 0),
        "wins":          s.get("wins", 0),
    }


def hyperopt_window(is_start: str, is_end: str) -> dict:
    cmd = [
        sys.executable, "-m", "freqtrade", "hyperopt",
        "--config", CONFIG,
        "--strategy", STRATEGY,
        "--strategy-path", STRAT_PATH,
        "--hyperopt-loss", LOSS,
        "--spaces", "buy", "sell",
        "--timerange", f"{is_start}-{is_end}",
        "--pairs", *PAIRS,
        "--epochs", str(EPOCHS),
    ]
    run(cmd)
    # Freqtrade writes tuned params to tiered_exit_breakout.json
    if not PARAMS_FILE.exists():
        return {}
    with open(PARAMS_FILE) as f:
        return json.load(f)


def backtest_window(start: str, end: str) -> dict:
    cmd = [
        sys.executable, "-m", "freqtrade", "backtesting",
        "--config", CONFIG,
        "--strategy", STRATEGY,
        "--strategy-path", STRAT_PATH,
        "--timerange", f"{start}-{end}",
        "--pairs", *PAIRS,
    ]
    run(cmd)
    meta = most_recent_meta()
    if not meta:
        return {}
    return parse_backtest_result(meta)


def main():
    start_ts = time.time()
    print("=" * 80)
    print(f"  Walk-Forward Validation — {STRATEGY}")
    print(f"  Started: {datetime.now().isoformat(timespec='seconds')}")
    print(f"  Windows: {len(WINDOWS)}  |  Epochs/window: {EPOCHS}  |  Pairs: {PAIRS}")
    print("=" * 80)

    # Preserve the current params file (full-span hyperopt result)
    if PARAMS_FILE.exists() and not PARAMS_BACKUP.exists():
        shutil.copy2(PARAMS_FILE, PARAMS_BACKUP)
        print(f"[setup] Backed up current params → {PARAMS_BACKUP.name}")

    WF_PARAMS_DIR.mkdir(exist_ok=True)

    rows = []
    for i, (is_s, is_e, oos_s, oos_e, label) in enumerate(WINDOWS, 1):
        t0 = time.time()
        print(f"\n{'─' * 80}")
        print(f"  [{i}/{len(WINDOWS)}] {label}")
        print(f"  IS:  {is_s} → {is_e}   (hyperopt, {EPOCHS} epochs)")
        print(f"  OOS: {oos_s} → {oos_e}  (backtest with IS-tuned params)")
        print(f"{'─' * 80}")

        params = hyperopt_window(is_s, is_e)
        if not params:
            print(f"  [!] Hyperopt produced no params for {label}, skipping.")
            continue

        # Snapshot params for this window
        shutil.copy2(PARAMS_FILE, WF_PARAMS_DIR / f"w{i:02d}_{is_s}_{is_e}.json")

        # IS performance (backtest IS range with the just-tuned params)
        is_res = backtest_window(is_s, is_e)
        # OOS performance (next window)
        oos_res = backtest_window(oos_s, oos_e)

        elapsed = time.time() - t0
        rows.append({
            "label": label,
            "is": is_res,
            "oos": oos_res,
            "params": params.get("params", params),
            "elapsed_s": round(elapsed, 1),
        })
        print(f"  [✓] Done in {elapsed/60:.1f} min")
        print(f"      IS : profit={is_res.get('profit_pct',0):>7.2f}%  sharpe={is_res.get('sharpe',0):.2f}  trades={is_res.get('trades',0)}")
        print(f"      OOS: profit={oos_res.get('profit_pct',0):>7.2f}%  sharpe={oos_res.get('sharpe',0):.2f}  trades={oos_res.get('trades',0)}")

    # ────────── Restore backup ──────────
    if PARAMS_BACKUP.exists():
        shutil.copy2(PARAMS_BACKUP, PARAMS_FILE)
        print(f"\n[teardown] Restored {PARAMS_FILE.name} from backup")

    # ────────── Report ──────────
    print(f"\n{'=' * 80}")
    print(f"  Walk-Forward Results — {STRATEGY}")
    print(f"{'=' * 80}\n")

    hdr = f"{'Window':<38} {'IS %':>9} {'IS Shp':>8} {'OOS %':>9} {'OOS Shp':>8} {'OOS DD%':>9}"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print(
            f"{r['label']:<38}"
            f" {r['is'].get('profit_pct', 0):>8.2f}%"
            f" {r['is'].get('sharpe', 0):>8.2f}"
            f" {r['oos'].get('profit_pct', 0):>8.2f}%"
            f" {r['oos'].get('sharpe', 0):>8.2f}"
            f" {r['oos'].get('max_drawdown', 0):>8.2f}%"
        )

    if rows:
        avg_is_profit   = sum(r['is'].get('profit_pct', 0)  for r in rows) / len(rows)
        avg_oos_profit  = sum(r['oos'].get('profit_pct', 0) for r in rows) / len(rows)
        avg_is_sharpe   = sum(r['is'].get('sharpe', 0)      for r in rows) / len(rows)
        avg_oos_sharpe  = sum(r['oos'].get('sharpe', 0)     for r in rows) / len(rows)

        profit_wfe = (avg_oos_profit / avg_is_profit * 100) if avg_is_profit else 0
        sharpe_wfe = (avg_oos_sharpe / avg_is_sharpe * 100) if avg_is_sharpe else 0

        pass_wfe    = profit_wfe >= 50 and sharpe_wfe >= 50
        pass_sharpe = avg_oos_sharpe >= 1.0
        overall     = "PASS ✓  — ready for Phase 5" if (pass_wfe and pass_sharpe) else "FAIL ✗  — strategy still overfit"

        print(f"\n{'=' * 80}")
        print(f"  Avg IS  profit: {avg_is_profit:>7.2f}%     Avg IS  Sharpe: {avg_is_sharpe:.2f}")
        print(f"  Avg OOS profit: {avg_oos_profit:>7.2f}%     Avg OOS Sharpe: {avg_oos_sharpe:.2f}")
        print(f"  Profit WFE: {profit_wfe:>6.1f}%  (target > 50%)")
        print(f"  Sharpe WFE: {sharpe_wfe:>6.1f}%  (target > 50%)")
        print(f"  OOS Sharpe >= 1.0: {'YES' if pass_sharpe else 'NO'}")
        print(f"  Overall:    {overall}")
        print(f"  Total runtime: {(time.time() - start_ts)/60:.1f} min")
        print(f"{'=' * 80}\n")

    # Persist a JSON summary
    summary_file = ROOT / "user_data" / "wf_breakout_summary.json"
    with open(summary_file, "w") as f:
        json.dump({"windows": rows, "completed_at": datetime.now().isoformat()}, f, indent=2)
    print(f"Summary saved to {summary_file}")


if __name__ == "__main__":
    main()
