"""Render the approved BTC window from archived candles, indexed by target candle open."""
import argparse
from pathlib import Path
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter
import numpy as np
import pandas as pd


def draw(bundle, output):
    sys.path.insert(0, str(bundle.resolve()))
    from slope_view import load
    bars = load(bundle.parent / "btc-1m-20261130")
    window = slice("2026-11-16 14:30", "2026-11-16 15:14")
    d = bars.loc[window]
    prev = bars.shift(1).loc[window]
    assert len(d) == 45 and (prev.target_time == d.index).all()
    low = 10000 * (d.low - prev.close) / prev.close
    high = 10000 * (d.high - prev.close) / prev.close
    drift = (low + high) / 2
    np.testing.assert_allclose(drift, prev.center_move, atol=1e-8)
    hdr = bundle.parent / "btc-1m-atr-20261130/atr14/holdout.csv.gz"
    audit = pd.read_csv(hdr, usecols=["target_time","low_bps","high_bps","ema10","ema200","log20"],
                        index_col="target_time", parse_dates=True).loc[d.index]
    for actual, col in [(low,"low_bps"),(high,"high_bps"),(prev.ema10_3,"ema10"),
                        (prev.ema200_3,"ema200"),(prev.close_20,"log20")]:
        np.testing.assert_allclose(actual, audit[col], atol=1e-7)

    fig, (price, span, comp) = plt.subplots(3, sharex=True, figsize=(12.8,9),
        height_ratios=[1.05,1,1.08], layout="constrained")
    x = np.arange(len(d))
    price.vlines(x,d.low,d.high,color="#314558",lw=1.15)
    price.bar(x,(d.close-d.open).abs(),bottom=d[["close","open"]].min(axis=1),width=.45,
              color=np.where(d.close>=d.open,"#489388","#374859"),edgecolor="#314558",lw=.5)
    price.plot(x,d.ema10,color="#b45218",lw=1.7,label="EMA10")
    price.plot(x,d.ema200,color="#286899",ls="--",lw=1.7,label="EMA200")
    midpoint = (d.high + d.low) / 2
    np.testing.assert_allclose((midpoint-prev.close)/prev.close*10000, drift, atol=1e-8)
    price.plot(x, midpoint, color="#78438c", lw=1.3, marker="o", ms=4.6,
               markeredgecolor="white", markeredgewidth=.65, zorder=4,
               label="Realized high–low midpoint")
    price.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    price.set(title="BTCUSDT perpetual · one-minute candles",ylabel="Price (USDT)")
    span.vlines(x,low,high,color="#65889c",lw=1.65,label="Realized low to high")
    for series in (low,high):
        span.hlines(series,x-.14,x+.14,color="#547a90",lw=1.65)
    span.scatter(x,drift,color="#222b35",s=17,zorder=3,label="Realized midpoint")
    span.set(title="Where the realized range landed relative to the preceding close",ylabel="Offset (BPS)")
    comp.plot(x,drift,color="#252d38",lw=1.65,marker="o",ms=2.6,label="Realized midpoint drift")
    for col,label,color,style in [("ema10_3","EMA10 · 3 closes","#b45218","-"),
                                 ("ema200_3","EMA200 · 3 closes","#286899","--"),
                                 ("close_20","Raw price · 20 closes","#138578","-.")]:
        comp.plot(x,prev[col],color=color,ls=style,lw=1.55,label=label)
    comp.set(title="Realized drift versus one bar of slope measured at the preceding close",
             ylabel="One-bar shift (BPS)",xlabel="Realized candle open time · 16 November 2026 UTC")
    for axis in (price,span,comp):
        axis.grid(axis="y",alpha=.18)
        axis.spines[["top","right"]].set_visible(False)
        axis.legend(ncol=4,frameon=False,loc="upper right",fontsize=9)
        axis.margins(x=.015,y=.15)
    for axis in (span,comp):
        axis.axhline(0,lw=1,ls=":",color="#455869")
    ticks=np.arange(0,len(d),5)
    comp.set_xticks(ticks,d.index[ticks].strftime("%H:%M"))
    fig.savefig(output,dpi=150)
    plt.close(fig)
    print("14:30 UTC", dict(prior_close=prev.close.iloc[0],close=d.close.iloc[0],low_bps=low.iloc[0],
                            high_bps=high.iloc[0],drift_bps=drift.iloc[0]))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("bundle",type=Path,help="BTC approved-band folder containing slope_view.py")
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    draw(args.bundle,args.output)
