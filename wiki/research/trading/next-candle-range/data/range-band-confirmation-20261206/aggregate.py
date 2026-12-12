"""Aggregate all Stage 1-3 range-band confirmation runs into canonical summary CSVs."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
OUT = ROOT / "aggregated"

TOP10_1M = [
    "BTCUSDT",
    "ETHUSDT",
    "XRPUSDT",
    "BNBUSDT",
    "SOLUSDT",
    "TRXUSDT",
    "DOGEUSDT",
    "ADAUSDT",
    "HYPEUSDT",
    "LINKUSDT",
]
LADDER_SYMS = ["BTCUSDT", "ETHUSDT", "SOLUSDT"]
LADDER_TFS = ["1m", "5m", "15m", "30m", "1h", "4h", "1d"]
KEY_MODELS = [
    "fixed_atr14",
    "q10_q90_atr14",
    "q10_q90_atr14_centered",
    "calibrated_sym_atr14",
    "q10_q90_dual_atr",
]


def load_summary(symbol: str, interval: str) -> dict[str, object]:
    path = RESULTS / f"{symbol}_{interval}_summary.json"
    return json.loads(path.read_text())


def build_table(pairs: list[tuple[str, str]]) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows: list[dict[str, object]] = []
    regime_rows: list[dict[str, object]] = []
    for sym, tf in pairs:
        s = load_summary(sym, tf)
        models = s["models"]
        regimes = s["regimes"]
        for m in KEY_MODELS:
            md = models[m]
            rows.append(
                {
                    "symbol": sym,
                    "interval": tf,
                    "gap_count": s["gap_count"],
                    "slices": md["slices"],
                    "total_bars": md["total_bars"],
                    "model": m,
                    "pooled_cov": md["pooled_coverage"],
                    "min_cov": md["slice_cov_min"],
                    "med_cov": md["slice_cov_median"],
                    "max_cov": md["slice_cov_max"],
                    "std_cov": md["slice_cov_std"],
                    "low_breach": md["pooled_low_breach"],
                    "high_breach": md["pooled_high_breach"],
                    "both_breach": md["pooled_both_breach"],
                    "width_bps": md["pooled_width_bps"],
                    "actual_hl_bps": md["pooled_actual_hl_bps"],
                    "width_ratio": md["width_to_actual_ratio"],
                    "endpoint_mae_bps": md["pooled_endpoint_mae_bps"],
                    "k_median": md.get("k_median"),
                    "worst_slice": md["worst_slice"],
                    "best_slice": md["best_slice"],
                }
            )
        for m in ("fixed_atr14", "q10_q90_atr14", "calibrated_sym_atr14", "q10_q90_dual_atr"):
            if m in regimes and "above 2x" in regimes[m]:
                r = regimes[m]["above 2x"]
                regime_rows.append(
                    {
                        "symbol": sym,
                        "interval": tf,
                        "model": m,
                        "n_above_2x": r["n"],
                        "cov_above_2x": r["pooled_coverage"],
                        "width_bps_above_2x": r["pooled_width_bps"],
                        "actual_hl_bps_above_2x": r["pooled_actual_hl_bps"],
                    }
                )
    return pd.DataFrame(rows), pd.DataFrame(regime_rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    s2_pairs = [(sym, "1m") for sym in TOP10_1M]
    s3_pairs = [(sym, tf) for sym in LADDER_SYMS for tf in LADDER_TFS]

    s2_df, s2_reg = build_table(s2_pairs)
    s3_df, s3_reg = build_table(s3_pairs)

    s2_df.to_csv(OUT / "stage2_top10_1m_summary.csv", index=False)
    s2_reg.to_csv(OUT / "stage2_top10_1m_above2x.csv", index=False)
    s3_df.to_csv(OUT / "stage3_tf_ladder_summary.csv", index=False)
    s3_reg.to_csv(OUT / "stage3_tf_ladder_above2x.csv", index=False)

    print("=== STAGE 2: TOP-10 CRYPTO PERPS (1m, 26 slices, 524,160 bars each) ===")
    piv = s2_df.pivot(index="symbol", columns="model", values="pooled_cov").loc[TOP10_1M, KEY_MODELS]
    piv_std = s2_df.pivot(index="symbol", columns="model", values="std_cov").loc[TOP10_1M, KEY_MODELS]
    k_med = s2_df[s2_df["model"] == "calibrated_sym_atr14"].set_index("symbol")["k_median"].loc[TOP10_1M]
    reg_piv = s2_reg.pivot(index="symbol", columns="model", values="cov_above_2x").loc[TOP10_1M]
    for sym in TOP10_1M:
        print(
            f"{sym:9s} | fix={piv.loc[sym,'fixed_atr14']:.4f} (±{piv_std.loc[sym,'fixed_atr14']:.4f}) "
            f"| q10/90={piv.loc[sym,'q10_q90_atr14']:.4f} (±{piv_std.loc[sym,'q10_q90_atr14']:.4f}) "
            f"| ctr={piv.loc[sym,'q10_q90_atr14_centered']:.4f} "
            f"| cal={piv.loc[sym,'calibrated_sym_atr14']:.4f} (k={k_med.loc[sym]:.3f}, ±{piv_std.loc[sym,'calibrated_sym_atr14']:.4f}) "
            f"| dual={piv.loc[sym,'q10_q90_dual_atr']:.4f} "
            f"| >2x: fix={reg_piv.loc[sym,'fixed_atr14']:.3f} q={reg_piv.loc[sym,'q10_q90_atr14']:.3f} dual={reg_piv.loc[sym,'q10_q90_dual_atr']:.3f}"
        )

    print("\n=== STAGE 3: TIMEFRAME LADDER (BTC, ETH, SOL across 1m -> 1d) ===")
    for sym in LADDER_SYMS:
        print(f"\n--- {sym} ---")
        sub = s3_df[s3_df["symbol"] == sym]
        rsub = s3_reg[s3_reg["symbol"] == sym]
        sp = sub.pivot(index="interval", columns="model", values="pooled_cov").loc[LADDER_TFS, KEY_MODELS]
        ss = sub.pivot(index="interval", columns="model", values="std_cov").loc[LADDER_TFS, KEY_MODELS]
        sk = sub[sub["model"] == "calibrated_sym_atr14"].set_index("interval")["k_median"].loc[LADDER_TFS]
        sl = sub[sub["model"] == "fixed_atr14"].set_index("interval")[["slices", "total_bars", "gap_count"]].loc[LADDER_TFS]
        rp = rsub.pivot(index="interval", columns="model", values="cov_above_2x").loc[LADDER_TFS]
        lb_q = sub[sub["model"] == "q10_q90_atr14"].set_index("interval")
        lb_c = sub[sub["model"] == "q10_q90_atr14_centered"].set_index("interval")
        for tf in LADDER_TFS:
            skew_c = (lb_c.loc[tf, "low_breach"] - lb_c.loc[tf, "high_breach"]) * 100
            skew_q = (lb_q.loc[tf, "low_breach"] - lb_q.loc[tf, "high_breach"]) * 100
            print(
                f"{tf:4s} (sl={int(sl.loc[tf,'slices']):2d}, n={int(sl.loc[tf,'total_bars']):6d}, g={int(sl.loc[tf,'gap_count'])}) | "
                f"fix={sp.loc[tf,'fixed_atr14']:.4f} | "
                f"q10/90={sp.loc[tf,'q10_q90_atr14']:.4f} (±{ss.loc[tf,'q10_q90_atr14']:.4f}) | "
                f"cal={sp.loc[tf,'calibrated_sym_atr14']:.4f} (k={sk.loc[tf]:.3f}, ±{ss.loc[tf,'calibrated_sym_atr14']:.4f}) | "
                f"dual={sp.loc[tf,'q10_q90_dual_atr']:.4f} | "
                f">2x: fix={rp.loc[tf,'fixed_atr14']:.3f} dual={rp.loc[tf,'q10_q90_dual_atr']:.3f} | "
                f"lo-hi skew: ctr={skew_c:+.2f}pp q={skew_q:+.2f}pp"
            )


if __name__ == "__main__":
    main()
