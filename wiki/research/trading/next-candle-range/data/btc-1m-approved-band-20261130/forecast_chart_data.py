"""Emit the series and full-period scores for the midpoint forecast chart as JSON.

Run with mm_v04/backend on PYTHONPATH and pass the next-candle-range raw folder.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from app.lib.indicators.moving_averages.ema_padded import EMA_P


def chart_data(root: Path) -> dict:
    sys.path[:0] = [str(root / "btc-1m-fit-20261130"), str(root / "btc-1m-approved-band-20261130")]
    from fit_audit import centered, load
    from midpoint_slopes import score

    source = root / "btc-1m-20261130"
    bars = load(source)  # Index is the target open, one minute after the source open.
    archive = source / "archive"
    columns = ["open_time", "volume", "quote_volume"]
    volumes = pd.concat([pd.read_csv(archive / item["file"], usecols=columns)
                         for item in json.loads((source / "sources.json").read_text())])
    times = pd.to_datetime(volumes.open_time, unit="ms", utc=True) + pd.Timedelta(minutes=1)
    assert bars.index.equals(pd.Index(times))
    vwap = volumes.quote_volume.to_numpy() / volumes.volume.replace(0, np.nan).to_numpy()
    mid = (bars.high + bars.low) / 2
    inputs = {"Close": bars.close, "HL2": mid, "HLC3": (2 * mid + bars.close) / 3}
    last_move = 10_000 * mid.diff() / mid.shift(1)
    moves = {
        "Repeat last midpoint move": last_move,
        "Prior close": 10_000 * (bars.close - mid) / mid,
    }
    for name, source_price in {**inputs, "VWAP": vwap}.items():
        moves[f"{name} · raw / 2 bars"] = 10_000 * np.log(pd.Series(np.asarray(source_price), index=bars.index)).diff()
    for span in (10, 200):
        for name, px in inputs.items():
            slope, _ = centered(EMA_P(px.to_numpy(), span), 3)
            moves[f"{name} · EMA{span} / 3 bars"] = pd.Series(slope, index=bars.index)
    actual = (10_000 * (mid.shift(-1) - mid) / mid).loc["2026-11-15":"2026-11-28"]
    np.testing.assert_allclose(last_move.loc[actual.index].iloc[1:], actual.iloc[:-1])
    visible = slice("2026-11-16 14:30", "2026-11-16 15:14")
    assert len(actual) == 20160 and len(actual.loc[visible]) == 45
    assert np.all((vwap[-20161:] >= bars.low.iloc[-20161:] - 1e-7) & (vwap[-20161:] <= bars.high.iloc[-20161:] + 1e-7))
    result = {}
    for name, series in moves.items():
        values = series.loc[actual.index]
        assert np.isfinite(values).all()
        all_scores = score(actual, values)
        window_scores = score(actual.loc[visible], values.loc[visible])
        result[name] = dict(values=values.loc[visible].tolist(), full=all_scores, window=window_scores)
    assert result["Prior close"]["full"]["correct"] == 15087
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(json.dumps(chart_data(parser.parse_args().root.resolve()), allow_nan=False))
