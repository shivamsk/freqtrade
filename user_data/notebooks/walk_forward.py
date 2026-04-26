"""
Walk-forward validation: 8 x 2-month OOS windows (2025-01 to 2026-04).
Parameters fixed from Hyperopt run on IS period (2023-04 to 2025-01).
Calculates per-window Sharpe and overall WFE vs IS Sharpe.
"""
import subprocess, json, zipfile, os, sys
from pathlib import Path

ROOT = Path(__file__).parents[2]
RESULTS_DIR = ROOT / "user_data" / "backtest_results"

IS_SHARPE = 2.00   # daily wallet balance Sharpe from IS backtest

WINDOWS = [
    ("20250101", "20250301"),
    ("20250301", "20250501"),
    ("20250501", "20250701"),
    ("20250701", "20250901"),
    ("20250901", "20251101"),
    ("20251101", "20260101"),
    ("20260101", "20260301"),
    ("20260301", "20260418"),
]

def run_backtest(start: str, end: str) -> dict:
    cmd = [
        sys.executable, "-m", "freqtrade", "backtesting",
        "--config", str(ROOT / "user_data" / "config-backtest.json"),
        "--strategy", "TieredExitHyperopt",
        "--strategy-path", str(ROOT / "user_data" / "strategies"),
        "--timerange", f"{start}-{end}",
    ]
    subprocess.run(cmd, capture_output=True, cwd=ROOT)

    # Find the most recently written meta.json
    metas = sorted(RESULTS_DIR.glob("*.meta.json"), key=os.path.getmtime)
    if not metas:
        return {}
    with open(metas[-1]) as f:
        meta = json.load(f)

    # Full result is in the paired zip
    zip_path = metas[-1].with_suffix("").with_suffix(".zip")
    if not zip_path.exists():
        return meta

    with zipfile.ZipFile(zip_path) as zf:
        names = [n for n in zf.namelist() if n.endswith(".json") and "meta" not in n]
        if not names:
            return meta
        with zf.open(names[0]) as jf:
            full = json.load(jf)

    strategy_data = full.get("strategy", {})
    key = next(iter(strategy_data), None)
    if not key:
        return meta

    results = strategy_data[key].get("results_per_date", {})
    s = strategy_data[key]
    return {
        "profit_pct":   round(s.get("profit_total_abs", 0) / 20000 * 100, 2),
        "sharpe":       round(s.get("sharpe", 0), 3),
        "max_drawdown": round(s.get("max_drawdown_account", 0) * 100, 2),
        "win_rate":     round(s.get("wins", 0) / max(s.get("total_trades", 1), 1) * 100, 1),
        "profit_factor":round(s.get("profit_factor", 0), 2),
        "trades":       s.get("total_trades", 0),
    }


def main():
    print(f"\n{'='*72}")
    print(f"  Walk-Forward Validation — IS Sharpe (daily): {IS_SHARPE}")
    print(f"  Fixed params from Hyperopt (2023-04 → 2025-01)")
    print(f"{'='*72}\n")

    header = f"{'Window':<22} {'Profit%':>8} {'Sharpe':>8} {'MaxDD%':>8} {'WinRate':>8} {'PF':>6} {'Trades':>7}"
    print(header)
    print("-" * len(header))

    sharpes = []
    for start, end in WINDOWS:
        label = f"{start[:4]}-{start[4:6]}  →  {end[:4]}-{end[4:6]}"
        res = run_backtest(start, end)
        if not res:
            print(f"  {label:<20}  (no trades / no data)")
            continue
        sharpe = res.get("sharpe", 0)
        sharpes.append(sharpe)
        print(
            f"  {label:<20}"
            f"  {res.get('profit_pct', 0):>7.2f}%"
            f"  {sharpe:>8.3f}"
            f"  {res.get('max_drawdown', 0):>7.2f}%"
            f"  {res.get('win_rate', 0):>7.1f}%"
            f"  {res.get('profit_factor', 0):>6.2f}"
            f"  {res.get('trades', 0):>7}"
        )

    if sharpes:
        avg_oos_sharpe = sum(sharpes) / len(sharpes)
        wfe = avg_oos_sharpe / IS_SHARPE * 100
        print(f"\n{'='*72}")
        print(f"  Avg OOS Sharpe : {avg_oos_sharpe:.3f}")
        print(f"  IS  Sharpe     : {IS_SHARPE:.3f}")
        print(f"  WFE            : {wfe:.1f}%  (target: > 50%)")
        status = "PASS ✓" if wfe >= 50 else "FAIL — strategy likely overfit, re-optimise"
        print(f"  Status         : {status}")
        print(f"{'='*72}\n")

if __name__ == "__main__":
    main()
