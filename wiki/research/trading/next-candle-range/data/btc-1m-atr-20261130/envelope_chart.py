"""Draw the fixed close ± ATR bands from the BTC pilot's saved minute-level ATR inputs."""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def read_window(source: Path, period: int) -> pd.DataFrame:
    cols = ["target_time", "close", "width", "next_open", "next_high", "next_low", "next_close"]
    data = pd.read_csv(source / f"atr{period}/holdout.csv.gz", usecols=cols,
                       parse_dates=["target_time"], index_col="target_time")
    return data.loc["2026-11-16 14:30":"2026-11-16 15:14"]


def render(source: Path, output: Path) -> None:
    a = read_window(source, 1)
    b = read_window(source, 14)
    pd.testing.assert_frame_equal(a.drop(columns="width"), b.drop(columns="width"))
    assert len(a) == 45 and a.index.to_series().diff().dropna().eq(pd.Timedelta(minutes=1)).all()
    x = np.arange(len(a))
    fig, (px, widths) = plt.subplots(2, 1, sharex=True, figsize=(13, 7.5),
                                      height_ratios=[1.5, 1], layout="constrained")
    px.vlines(x, a.next_low, a.next_high, color="#283d4b", lw=1.3)
    px.bar(x, (a.next_close-a.next_open).abs(), bottom=a[["next_open","next_close"]].min(axis=1),
           width=.32, color=np.where(a.next_close >= a.next_open, "#258971", "#394756"), label="Realized candle")
    for data, period, color, dx, style in [(a, 1, "#ab4616", -.27, "--"), (b, 14, "#225f9d", .27, "-")]:
        # The recorded width column is one ATR, in BPS of the forecast close.
        atr = data.close * data.width / 10_000
        low, high = data.close - atr, data.close + atr
        np.testing.assert_allclose((high-low)/data.close*10_000, 2*data.width)
        np.testing.assert_allclose((high+low)/2, data.close)
        px.hlines(low, x+dx-.115, x+dx+.115, colors=color, lw=2.2)
        px.hlines(high, x+dx-.115, x+dx+.115, colors=color, lw=2.2, label=f"Close ± ATR({period})")
        widths.plot(x, 2*data.width, color=color, ls=style, lw=1.7, label=f"2 × ATR({period})")
        row = 1  # 14:31 UTC target
        print(period, data.close.iloc[row], atr.iloc[row], low.iloc[row], high.iloc[row])
    widths.plot(x, (a.next_high-a.next_low)/a.close*10_000, color="#26323c", lw=1.4,
                marker=".", label="Realized high–low")
    px.set(ylabel="BTCUSDT price (USDT)", title="Next candle with bands centered on the preceding close")
    widths.set(ylabel="Full width (BPS)", xlabel="Target candle open (UTC)", title="Full band width and realized candle width")
    for axis in (px, widths):
        axis.legend(ncol=3, loc="upper right")
        axis.grid(axis="y", alpha=.2)
        axis.spines[["top", "right"]].set_visible(False)
        axis.margins(x=.012, y=.14)
    ticks = np.arange(0,len(a),5)
    widths.set_xticks(ticks, a.index[ticks].strftime("%H:%M"))
    fig.suptitle("BTC perpetual  ·  1 minute  ·  16 November 2026", fontsize=15)
    fig.savefig(output, dpi=145)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path, help="Dated ATR replay folder containing atr1 and atr14")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(args.source, args.output)
