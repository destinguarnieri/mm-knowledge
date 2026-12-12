"""Replay with mm_v04/backend on PYTHONPATH. Pass the next-candle-range raw directory."""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from app.lib.indicators.moving_averages.ema_padded import EMA_P


def score(drift: pd.Series, shift: pd.Series) -> dict[str, float | int]:
    eligible = drift.abs() > 1e-8
    direction = np.sign(shift.where(shift.abs() > 1e-8, 0))
    return {
        "n": len(drift),
        "nonflat": int(eligible.sum()),
        "correct": int((direction[eligible] == np.sign(drift[eligible])).sum()),
        "neutral_calls": int((direction[eligible] == 0).sum()),
        "center_mae_bps": (drift - shift).abs().mean(),
    }


def main(root: Path) -> None:
    sys.path.insert(0, str(root / "btc-1m-fit-20261130"))
    from fit_audit import centered, load

    # The loader labels each completed source bar by the following candle's open.
    bars = load(root / "btc-1m-20261130")
    mid = (bars.high + bars.low) / 2
    delta = mid.shift(-1) - mid
    drift = (10_000 * delta / mid).loc["2026-11-15":"2026-11-28"]
    saved = pd.read_csv(root / "btc-1m-atr-20261130/atr14/holdout.csv.gz",
                        index_col="target_time", parse_dates=True)
    assert len(drift) == 20160 and drift.index.equals(saved.index)
    np.testing.assert_allclose(mid.shift(-1).loc[drift.index], (saved.next_high + saved.next_low) / 2)
    np.testing.assert_allclose(bars.close.loc[drift.index], saved.close)
    forecasts = {"Prior midpoint": drift * 0, "Prior close": (10_000 * (bars.close - mid) / mid).loc[drift.index]}
    for span in (10, 200):
        for name, source in {"Close": bars.close, "HL2": mid, "HLC3": (2 * mid + bars.close) / 3}.items():
            slope, _ = centered(EMA_P(source.to_numpy(), span), 3)
            shift = pd.Series(slope, index=bars.index).loc[drift.index]
            assert np.isfinite(shift).all()
            if name == "Close":
                np.testing.assert_allclose(shift, saved[f"ema{span}"], atol=1e-7)
            forecasts[f"{name} EMA{span}"] = shift
    scores = pd.DataFrame({name: score(drift, shift) for name, shift in forecasts.items()}).T
    scores["sign_accuracy_pct"] = 100 * scores.correct / scores.nonflat
    scores.loc["Prior midpoint", "sign_accuracy_pct"] = np.nan
    print(scores.round(4).to_string())
    print(f"Always-up share on moving midpoints: {(drift[drift.abs() > 1e-8] > 0).mean():.4%}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root.resolve())
