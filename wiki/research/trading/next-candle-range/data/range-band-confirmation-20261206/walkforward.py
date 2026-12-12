"""Standardized walk-forward runner and Part 1 parity gate for range-band confirmation."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import pandas as pd

from bands import build_feature_frame, evaluate_slice
from sources import BinanceVisionSource, load_from_existing_archive_bundle

ROOT = Path(__file__).resolve().parent
PART1_ARCHIVE = ROOT.parent / "btc-1m-20261130"


@dataclass(frozen=True, slots=True)
class TimeframeSchedule:
    """All schedules preserve the exact 60:14 (4.29:1) rolling train-to-test ratio."""

    interval: str
    start_month: str
    end_month: str
    anchor_end_utc: str  # exclusive upper bound of final slice
    test_days: int
    train_days: int
    num_slices: int
    min_train_bars: int
    min_test_bars: int


SCHEDULES: dict[str, TimeframeSchedule] = {
    # 26 non-overlapping 14-day slices (364d: 2025-11-30 .. 2026-11-28), 60d rolling train.
    # Slice 26 aligns exactly with Part 1 holdout (2026-11-15 .. 2026-11-28).
    "1m": TimeframeSchedule("1m", "2025-09", "2026-11", "2026-11-29", 14, 60, 26, 80_000, 18_000),
    "5m": TimeframeSchedule("5m", "2025-09", "2026-11", "2026-11-29", 14, 60, 26, 16_000, 3_600),
    # 15m: 28d test / 120d train (exact 2x scale -> 4.29:1), 36 slices (~2.76y)
    "15m": TimeframeSchedule("15m", "2023-08", "2026-11", "2026-11-29", 28, 120, 36, 10_000, 2_400),
    # 30m: 28d test / 120d train, 48 slices (~3.68y)
    "30m": TimeframeSchedule("30m", "2022-09", "2026-11", "2026-11-29", 28, 120, 48, 5_000, 1_200),
    # 1h: 56d test / 240d train (exact 4x scale -> 4.29:1), 26 slices (~4.0y)
    "1h": TimeframeSchedule("1h", "2022-01", "2026-11", "2026-11-29", 56, 240, 26, 5_000, 1_200),
    # 4h: 84d test / 360d train (exact 6x scale -> 4.29:1), 17 slices (~3.9y)
    "4h": TimeframeSchedule("4h", "2022-01", "2026-11", "2026-11-29", 84, 360, 17, 1_800, 450),
    # 1d: 168d test / 720d train (exact 12x scale -> 4.29:1), 9 slices (~4.14y on 2020-09..2026-11)
    "1d": TimeframeSchedule("1d", "2020-09", "2026-11", "2026-11-29", 168, 720, 9, 650, 150),
}


def run_parity_check() -> None:
    """Verify exact numerical match against Part 1 BTC 1m Nov 15-28 approved results."""
    series = load_from_existing_archive_bundle(PART1_ARCHIVE)
    frame = build_feature_frame(series.bars, "1m")

    train = frame[(frame.index >= "2026-09-02") & (frame.index < "2026-11-15")]
    cal_val = frame[(frame.index >= "2026-11-01") & (frame.index < "2026-11-15")]
    test = frame[(frame.index >= "2026-11-15") & (frame.index < "2026-11-29")]
    assert len(train) == 106_560 and len(test) == 20_160, (len(train), len(test))

    rows, _ = evaluate_slice(train, test, {"slice_id": "part1_parity"}, cal_window=cal_val)
    by_model = {str(r["model"]): r for r in rows}

    # Exact Part 1 documented targets from scores.csv & journal Entry 27 / Doc 0.
    checks = [
        ("fixed_atr14", "coverage", 0.72951389, 1e-5),
        ("fixed_atr14", "mean_width_bps", 20.54, 0.01),
        ("fixed_atr1", "coverage", 0.63546627, 1e-5),
        ("q10_q90_atr14", "coverage", 0.7994, 0.0005),
        ("q10_q90_atr14", "mean_width_bps", 22.75, 0.02),
        ("q10_q90_atr14_centered", "coverage", 0.7994, 0.0005),
        ("calibrated_sym_atr14", "coverage", 0.8438, 0.0005),
        ("calibrated_sym_atr14", "k_multiplier", 1.250, 0.002),
        ("q50_atr14", "endpoint_mae", 3.735, 0.002),
    ]
    print("=== PART 1 PARITY CHECK (BTCUSDT 1m, 2026-11-15 .. 2026-11-28) ===")
    for model, metric, expected, tol in checks:
        actual = float(by_model[model][metric])
        diff = abs(actual - expected)
        status = "PASS" if diff <= tol else "FAIL"
        print(f"  [{status}] {model:24s} {metric:15s} actual={actual:.6f} expected={expected:.6f} diff={diff:.6f}")
        if diff > tol:
            raise AssertionError(f"Parity failed on {model}.{metric}: {actual} vs {expected}")
    print("ALL PARITY CHECKS PASSED.")


def run_walkforward(
    symbol: str,
    interval: str,
    out_dir: Path,
    cache_root: Path,
    start_month_override: str | None = None,
) -> dict[str, object]:
    """Fetch verified data, run contiguous rolling walk-forward slices, and write CSVs."""
    sched = SCHEDULES[interval]
    start_m = start_month_override or sched.start_month
    src = BinanceVisionSource(cache_root=cache_root)
    series = src.load(symbol=symbol, interval=interval, start_month=start_m, end_month=sched.end_month)
    frame = build_feature_frame(series.bars, interval)

    anchor = pd.Timestamp(sched.anchor_end_utc, tz="UTC")
    all_slice_rows: list[dict[str, object]] = []
    all_regime_rows: list[dict[str, object]] = []

    for idx in range(sched.num_slices):
        # Number chronologically 1..N ending at anchor.
        slices_from_end = sched.num_slices - 1 - idx
        test_end = anchor - pd.Timedelta(days=slices_from_end * sched.test_days)
        test_start = test_end - pd.Timedelta(days=sched.test_days)
        train_start = test_start - pd.Timedelta(days=sched.train_days)

        train = frame[(frame.index >= train_start) & (frame.index < test_start)]
        test = frame[(frame.index >= test_start) & (frame.index < test_end)]
        if len(train) < sched.min_train_bars or len(test) < sched.min_test_bars:
            continue

        meta = {
            "venue": series.venue,
            "symbol": symbol,
            "interval": interval,
            "slice_index": idx + 1,
            "train_start": train_start.strftime("%Y-%m-%d"),
            "test_start": test_start.strftime("%Y-%m-%d"),
            "test_end": (test_end - pd.Timedelta(seconds=1)).strftime("%Y-%m-%d"),
            "train_n": int(len(train)),
        }
        s_rows, r_rows = evaluate_slice(train, test, meta)
        all_slice_rows.extend(s_rows)
        all_regime_rows.extend(r_rows)

    out_dir.mkdir(parents=True, exist_ok=True)
    slug = f"{symbol}_{interval}"
    slices_df = pd.DataFrame(all_slice_rows)
    regimes_df = pd.DataFrame(all_regime_rows)
    slices_path = out_dir / f"{slug}_slices.csv"
    regimes_path = out_dir / f"{slug}_regimes.csv"
    slices_df.to_csv(slices_path, index=False)
    regimes_df.to_csv(regimes_path, index=False)

    summary = summarize_run(symbol, interval, series.gap_count, series.archive_count, slices_df, regimes_df)
    (out_dir / f"{slug}_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def summarize_run(
    symbol: str,
    interval: str,
    gap_count: int,
    archive_count: int,
    slices_df: pd.DataFrame,
    regimes_df: pd.DataFrame,
) -> dict[str, object]:
    """Compute pooled, min/median/max slice distribution, and pooled regime coverage."""
    models_summary: dict[str, object] = {}
    for model_name, grp in slices_df.groupby("model", sort=False):
        n_total = int(grp["n"].sum())
        w = grp["n"].to_numpy(dtype=np.float64)
        pooled_cov = float(np.average(grp["coverage"], weights=w))
        pooled_width = float(np.average(grp["mean_width_bps"], weights=w))
        pooled_actual = float(np.average(grp["actual_width_bps"], weights=w))
        pooled_mae = float(np.average(grp["endpoint_mae"], weights=w))
        pooled_lo_b = float(np.average(grp["low_breach"], weights=w))
        pooled_hi_b = float(np.average(grp["high_breach"], weights=w))
        pooled_both_b = float(np.average(grp["both_breach"], weights=w))
        worst_idx = grp["coverage"].idxmin()
        best_idx = grp["coverage"].idxmax()

        entry: dict[str, object] = {
            "slices": int(len(grp)),
            "total_bars": n_total,
            "pooled_coverage": round(pooled_cov, 6),
            "slice_cov_min": round(float(grp["coverage"].min()), 6),
            "slice_cov_q25": round(float(grp["coverage"].quantile(0.25)), 6),
            "slice_cov_median": round(float(grp["coverage"].median()), 6),
            "slice_cov_q75": round(float(grp["coverage"].quantile(0.75)), 6),
            "slice_cov_max": round(float(grp["coverage"].max()), 6),
            "slice_cov_std": round(float(grp["coverage"].std(ddof=1)) if len(grp) > 1 else 0.0, 6),
            "worst_slice": f"{grp.loc[worst_idx, 'test_start']}..{grp.loc[worst_idx, 'test_end']}",
            "best_slice": f"{grp.loc[best_idx, 'test_start']}..{grp.loc[best_idx, 'test_end']}",
            "pooled_low_breach": round(pooled_lo_b, 6),
            "pooled_high_breach": round(pooled_hi_b, 6),
            "pooled_both_breach": round(pooled_both_b, 6),
            "pooled_width_bps": round(pooled_width, 4),
            "pooled_actual_hl_bps": round(pooled_actual, 4),
            "width_to_actual_ratio": round(pooled_width / pooled_actual, 4),
            "pooled_endpoint_mae_bps": round(pooled_mae, 4),
        }
        if "k_multiplier" in grp.columns and grp["k_multiplier"].notna().any():
            entry["k_median"] = round(float(grp["k_multiplier"].median()), 4)
            entry["k_min"] = round(float(grp["k_multiplier"].min()), 4)
            entry["k_max"] = round(float(grp["k_multiplier"].max()), 4)
        models_summary[str(model_name)] = entry

    regimes_summary: dict[str, dict[str, dict[str, float | int]]] = {}
    for (model_name, regime), grp in regimes_df.groupby(["model", "regime"], sort=False):
        w = grp["n"].to_numpy(dtype=np.float64)
        regimes_summary.setdefault(str(model_name), {})[str(regime)] = {
            "n": int(grp["n"].sum()),
            "pooled_coverage": round(float(np.average(grp["coverage"], weights=w)), 6),
            "pooled_width_bps": round(float(np.average(grp["mean_width_bps"], weights=w)), 4),
            "pooled_actual_hl_bps": round(float(np.average(grp["actual_width_bps"], weights=w)), 4),
        }

    return {
        "symbol": symbol,
        "interval": interval,
        "gap_count": gap_count,
        "archive_count": archive_count,
        "models": models_summary,
        "regimes": regimes_summary,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--parity-check", action="store_true")
    parser.add_argument("--symbol", type=str)
    parser.add_argument("--interval", type=str, choices=list(SCHEDULES))
    parser.add_argument("--start-month", type=str, default=None)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--cache-root", type=Path, default=ROOT / "cache")
    args = parser.parse_args()

    if args.parity_check:
        run_parity_check()
        return

    if not args.symbol or not args.interval:
        parser.error("Provide --parity-check or both --symbol and --interval")

    summary = run_walkforward(
        symbol=args.symbol,
        interval=args.interval,
        out_dir=args.out_dir,
        cache_root=args.cache_root,
        start_month_override=args.start_month,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
