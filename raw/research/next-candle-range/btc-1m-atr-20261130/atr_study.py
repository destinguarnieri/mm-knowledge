"""Replay the dated BTC 1m pilot with each ATR width. Add mm_v04/backend to PYTHONPATH."""
from __future__ import annotations
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
from app.lib.indicators.volatility.atr_padded import ATR_P

OUT = Path(__file__).resolve().parent


def atr_features(source, frame):
    manifest = json.loads((source/'sources.json').read_text())
    bars = pd.concat([pd.read_csv(source/'archive'/item['file']) for item in manifest], ignore_index=True)
    high, low, close = (bars[name].to_numpy() for name in ('high','low','close'))
    previous = np.r_[close[0],close[:-1]]
    tr = np.maximum(high,previous)-np.minimum(low,previous)
    frame_times = pd.DatetimeIndex(pd.to_datetime(bars.open_time,unit='ms',utc=True))+pd.Timedelta(minutes=1)
    result = pd.DataFrame(index=frame_times)
    for n in (1,14):
        atr=ATR_P(high,low,close,n)
        ref=pd.Series(tr).ewm(alpha=1/n,adjust=False).mean().to_numpy()
        np.testing.assert_allclose(atr,ref,rtol=1e-12)
        result[f'atr{n}']=atr/close*10000
    result['close_for_check']=close
    match=result.loc[frame.index]
    np.testing.assert_allclose(match.close_for_check,frame.close)
    return match


def width_stats(train,test,name):
    actual=test.high_bps-test.low_bps
    value=test.width
    base=(train.high_bps-train.low_bps).median()
    return dict(spec=name,n=len(test),correlation=value.corr(actual),width_mae=(value-actual).abs().mean(),
                constant_train_median_bps=base,constant_mae=(actual-base).abs().mean(),
                actual_mean=actual.mean(),width_mean=value.mean(),width_bias=(value-actual).mean())


def replay(pilot,frame,width_name):
    output=OUT/width_name
    output.mkdir(exist_ok=True)
    pilot.ROOT=output
    frame=frame.assign(width=frame[width_name])
    records,bands,selections=[],[],{}
    for fold,begin,end in pilot.FOLDS:
        if fold=='final':
            val=pd.DataFrame(records).query("model != 'fixed'").groupby(['anchor','model','spec']).endpoint_mae.mean()
            selections={k:g.droplevel([0,1]).idxmin() for k,g in val.groupby(level=[0,1])}
            pd.DataFrame([dict(anchor=k[0],model=k[1],spec=v,validation_mae=val.loc[(*k,v)])
                          for k,v in selections.items()]).to_csv(output/'selection.csv',index=False)
        pilot.evaluate_fold(frame,fold,begin,end,records,bands,selections)
    pd.DataFrame(records).to_csv(output/'scores.csv',index=False)
    pd.DataFrame(bands).to_csv(output/'bands.csv',index=False)
    test=frame.loc['2026-11-15':'2026-11-28']
    train=frame.loc[:'2026-11-14']
    width=width_stats(train,test,width_name)
    scored=pd.read_csv(output/'scores.csv').query("fold=='final' and anchor=='close' and model=='fixed' and spec=='zero'")
    np.testing.assert_allclose(width['width_mae'],scored.width_mae.iloc[0])
    return width


def chart(frame):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    sample=frame.loc['2026-11-16 14:30':'2026-11-16 15:14']
    assert len(sample)==45
    x=np.arange(len(sample))
    fig,(top,lower)=plt.subplots(2,1,sharex=True,figsize=(12,7),height_ratios=[1.25,1],layout='constrained')
    top.vlines(x,sample.next_low,sample.next_high,color='#394756',linewidth=1.2)
    top.bar(x,(sample.next_close-sample.next_open).abs(),bottom=sample[['next_close','next_open']].min(axis=1),
            width=.32,color=np.where(sample.next_close>=sample.next_open,'#26866e','#394756'),label='Actual next candle')
    for width,label,color,dx,style in [('atr1','ATR(1)','#b65219',-.26,'--'),('atr14','ATR(14)','#235c9e',.26,'-')]:
        for sign in (-1,1):
            price=sample.close*(1+sign*sample[width]/20000)
            top.hlines(price,x+dx-.105,x+dx+.105,color=color,lw=2,label=label+' endpoints' if sign==1 else None)
        lower.plot(x,sample[width],color=color,lw=1.7,ls=style,label=label+' forecast')
    lower.plot(x,sample.high_bps-sample.low_bps,color='#26323c',lw=1.3,marker='.',label='Actual next high–low')
    top.set(ylabel='BTCUSDT price',title='Next low and high with zero drift from the previous close')
    lower.set(ylabel='Full width (BPS)',xlabel='Target candle open (UTC)',title='Width known at forecast time versus the following minute’s realized width')
    for axis in (top,lower):
        axis.legend(loc='upper right',ncol=3,fontsize=9)
        axis.grid(axis='y',alpha=.2)
        axis.spines[['top','right']].set_visible(False)
        axis.margins(x=.012,y=.13)
    ticks=np.arange(0,len(sample),5)
    lower.set_xticks(ticks,sample.index[ticks].strftime('%H:%M'))
    fig.suptitle('BTC perpetual · 1 minute · 16 November 2026',fontsize=15)
    fig.savefig(OUT/'atr-overlay.png',dpi=145)
    plt.close(fig)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path,help='original btc-1m-20261130 bundle')
    source=parser.parse_args().source.resolve()
    spec=importlib.util.spec_from_file_location('pilot',source/'pilot.py')
    pilot=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pilot)
    frame=pilot.load_frame()  # includes source checksum, cadence and OHLC validation
    features=atr_features(source,frame)
    frame=frame.join(features[['atr1','atr14']])
    stats=[replay(pilot,frame,name) for name in ('atr1','atr14')]
    pd.DataFrame(stats).to_csv(OUT/'width-scores.csv',index=False)
    chart(frame)


if __name__=='__main__':
    main()
