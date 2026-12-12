"""Plot slopes at their own candle and score one-minute directional continuation."""
import argparse
from pathlib import Path
import hashlib
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import StrMethodFormatter

OUT = Path(__file__).resolve().parent


def load(source):
    parts=[]
    for item in json.loads((source/'sources.json').read_text()):
        path=source/'archive'/item['file']
        assert hashlib.sha256(path.read_bytes()).hexdigest()==item['sha256']
        parts.append(pd.read_csv(path,usecols=['open_time','open','high','low','close']))
    bars=pd.concat(parts,ignore_index=True).set_index('open_time')
    bars.index=pd.to_datetime(bars.index,unit='ms',utc=True)
    assert len(bars)==128160 and np.all(np.diff(bars.index.asi8)==bars.index.asi8[1]-bars.index.asi8[0])
    for name,span in [('ema10',10),('ema200',200)]:
        bars[name]=bars.close.ewm(span=span,adjust=False).mean()
    for name,k in [('ema10',3),('ema200',3),('close',20),('ema200',18),('ema200',42),('ema200',84)]:
        x=np.arange(k)-(k-1)/2
        b=np.correlate(np.log(bars[name]),x,mode='valid')*10000/(x@x)
        bars[f'{name}_{k}']=np.r_[np.full(k-1,np.nan),b]
    bars['target_time']=bars.index+pd.Timedelta(minutes=1)
    for name,price in [('close_move',bars.close.shift(-1)),('center_move',(bars.high+bars.low).shift(-1)/2)]:
        delta=price-bars.close
        bars[name]=delta.mask(delta.abs()<1e-8,0)/bars.close*10000
    return bars


def direction(bars,prior):
    bounds=bars.target_time.between(pd.Timestamp('2026-11-15',tz='UTC'),pd.Timestamp('2026-11-29',tz='UTC'),inclusive='left')
    d=bars[bounds].set_index('target_time')
    saved=pd.read_csv(prior/'atr14/holdout.csv.gz',index_col='target_time',parse_dates=True)
    assert len(d)==20160 and d.index.equals(saved.index)
    for a,b in [('ema10_3','ema10'),('ema200_3','ema200'),('close_20','log20')]:
        np.testing.assert_allclose(d[a],saved[b],atol=1e-7)
    np.testing.assert_allclose(d.center_move,(saved.low_bps+saved.high_bps)/2,atol=1e-7)
    records=[]
    for s in ['ema10_3','ema200_3','close_20','ema200_18','ema200_42','ema200_84']:
        for target in ['close_move','center_move']:
            subset=d[(d[target]!=0)&(d[s].abs()>1e-8)]
            matched=np.sign(subset[s])==np.sign(subset[target])
            records.append(dict(slope=s,target=target,n=len(subset),flats_excluded=len(d)-len(subset),
                matched=matched.mean(),always_up=(subset[target]>0).mean(),
                correlation=d[s].corr(d[target]),mean_move_slope_positive=d.loc[d[s]>1e-8,target].mean(),
                mean_move_slope_negative=d.loc[d[s]<-1e-8,target].mean()))
    result=pd.DataFrame(records)
    result.to_csv(OUT/'direction.csv',index=False)
    print(result.round(4).to_string(index=False))


def plot(d):
    x=np.arange(len(d))
    fig,(price,fast,slow)=plt.subplots(3,sharex=True,figsize=(12,8.4),
        height_ratios=[1.4,1,.83],layout='constrained')
    colors=['#ac4e11','#246599','#158470','#804780']
    price.vlines(x,d.low,d.high,lw=1,color='#263849')
    price.bar(x,(d.close-d.open).abs(),bottom=d[['open','close']].min(axis=1),width=.48,
              color=np.where(d.close>=d.open,'#41978c','#374658'),edgecolor='#384654',linewidth=.5)
    for name,label,color,style in [('ema10','EMA10',colors[0],'-'),('ema200','EMA200',colors[1],'--')]:
        price.plot(x,d[name],color=color,ls=style,lw=1.7,label=label)
    for col,label,color,style in [('ema10_3','EMA10 · 3 closes',colors[0],'-'),('ema200_3','EMA200 · 3 closes',colors[1],'--'),('close_20','Raw close · 20 closes',colors[2],'-.')]:
        fast.plot(x,d[col],color=color,ls=style,lw=1.8,label=label)
    for k,color,style in [(3,colors[1],'--'),(18,'#a65931','-'),(42,colors[2],'-.'),(84,colors[3],':')]:
        slow.plot(x,d[f'ema200_{k}'],color=color,ls=style,lw=1.8,label=f'{k} closes')
    price.yaxis.set_major_formatter(StrMethodFormatter('{x:,.0f}'))
    price.set(ylabel='Price (USDT)',title='BTCUSDT perpetual · one-minute candles and closing EMAs')
    fast.set(ylabel='Slope (BPS/bar)',title='Signed regression slopes through each completed candle')
    slow.set(ylabel='Slope (BPS/bar)',title='EMA200 slope by lookback · expanded vertical scale',xlabel='Candle open time · 16 November 2026 UTC')
    for axis in [price,fast,slow]:
        axis.legend(ncol=4,fontsize=9,loc='upper left')
        axis.grid(axis='y',alpha=.18)
        axis.spines[['top','right']].set_visible(False)
        axis.margins(x=.012,y=.23)
    for axis in [fast,slow]:
        axis.axhline(0,color='#647484',ls=':',lw=.9)
    ticks=np.arange(0,len(d),5)
    slow.set_xticks(ticks,d.index[ticks].strftime('%H:%M'))
    fig.savefig(OUT/'btc-price-and-slopes.png',dpi=150)
    plt.close(fig)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('atr_bundle',type=Path)
    args=parser.parse_args()
    frame=load(args.source)
    direction(frame,args.atr_bundle)
    sample=frame.loc['2026-11-16 14:30':'2026-11-16 15:14'].copy()
    assert len(sample)==45
    sample.to_csv(OUT/'chart-bars.csv',index_label='bar_open_utc')
    print(sample.loc['2026-11-16 14:36':'2026-11-16 14:40',['close','ema10_3','ema200_3','close_20','close_move','center_move']].round(2))
    plot(sample)
