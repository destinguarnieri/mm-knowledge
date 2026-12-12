"""Audit the saved forecasts, summarize paired differences, and draw the fixed chart window."""
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from sklearn.linear_model import LinearRegression

from pilot import ROOT, TARGETS, load_frame, lin_quantile


def paired_results(d):
    y=d[TARGETS].to_numpy()
    keys=('close_fixed_zero','close_fixed_ema10','close_fixed_ema200','close_fixed_log20','mid_fixed_zero',
          'close_quantile_range','close_quantile_ema10','close_xgb_range','close_xgb_ema10+return')
    def absolute_error(key):
        pred=d[[key+'_lo',key+'_hi']].to_numpy()
        return pd.Series(np.abs(pred-y).mean(axis=1),index=d.index)
    rec=[]
    rng=np.random.default_rng(17)
    for key in keys[1:]:
        base='close_quantile_range' if key=='close_quantile_ema10' else 'close_xgb_range' if key=='close_xgb_ema10+return' else keys[0]
        diff=absolute_error(key)-absolute_error(base)
        byday=diff.groupby(diff.index.date).mean().to_numpy()
        boot=rng.choice(byday,(10000,len(byday)),replace=True).mean(axis=1)
        rec.append(dict(spec=key,base=base,delta_mae=diff.mean(),better_days=(byday<0).sum(),
                        daily_boot_lo=np.quantile(boot,.025),daily_boot_hi=np.quantile(boot,.975)))
    pd.DataFrame(rec).to_csv(ROOT/'paired.csv',index=False)


def conditional_results(d):
    center=d[TARGETS].mean(axis=1)
    records=[]
    for slope in ('ema10','ema200','log20'):
        for name,sub in d.groupby(np.where(d[slope]>0,'positive','nonpositive')):
            for key in ('close_fixed_zero','close_fixed_'+slope,'close_quantile_ema10'):
                delta=sub[[key+'_lo',key+'_hi']].to_numpy()-sub[TARGETS].to_numpy()
                records.append(dict(slope=slope,sign=name,n=len(sub),forecast=key,
                                    mean_slope=sub[slope].mean(),actual_center=center.loc[sub.index].mean(),
                                    avg_endpoint_mae=np.abs(delta).mean(),center_mae=np.abs(delta.mean(axis=1)).mean()))
    pd.DataFrame(records).to_csv(ROOT/'by-slope-sign.csv',index=False)


def overlay(d):
    sub=d.loc['2026-11-16 14:30':'2026-11-16 15:14']
    assert len(sub)==45
    x=np.arange(len(sub))
    fig,(ax,bx)=plt.subplots(2,1,sharex=True,figsize=(13,7.2),height_ratios=[2,1],layout='constrained')
    ink='#26384a'
    ax.vlines(x,sub.next_low,sub.next_high,color=ink,linewidth=1)
    ax.bar(x,(sub.next_close-sub.next_open).abs(),bottom=sub[['next_close','next_open']].min(axis=1),
           width=.32,color=np.where(sub.next_close>=sub.next_open,'#459989','#36475e'),edgecolor=ink,linewidth=.45)
    legs=[Patch(facecolor=ink,label='Realized candle')]
    for key,color,dx,label in [('close_fixed_zero','#8e6296',-.29,'Zero-drift low / high'),
                               ('close_quantile_ema10','#bf5d08',.29,'Median forecast low / high')]:
        for side in ('lo','hi'):
            values=sub.close*(1+sub[key+'_'+side]/10000)
            ax.hlines(values,x+dx-.095,x+dx+.095,color=color,lw=2.1)
        legs.append(Line2D([],[],color=color,lw=2,label=label))
    ax.legend(handles=legs,ncol=3,loc='upper left',fontsize=9)
    ax.set(ylabel='BTCUSDT price (USDT)',title='Forecast endpoints against the following one-minute candle')
    bx.axhline(0,color='#77858e',lw=1,linestyle=':')
    bx.plot(x,sub[TARGETS].mean(axis=1),color=ink,lw=1.5,label='Realized center shift')
    for field,label,color,style in [('ema10','EMA10 slope','#ca6717','-'),('ema200','EMA200 slope','#4475a3','--'),
                                    ('log20','20 log closes','#218577','-.')]:
        bx.plot(x,sub[field],color=color,linestyle=style,lw=1.4,label=label)
    bx.legend(ncol=4,loc='upper left',fontsize=9)
    bx.set(ylabel='BPS from prior close',xlabel='Target candle open, UTC',title='One-bar slope projection versus realized center shift')
    ticks=np.arange(0,len(sub),5)
    bx.set_xticks(ticks,sub.index[ticks].strftime('%H:%M'))
    for axis in (ax,bx):
        axis.grid(axis='y',alpha=.20)
        axis.spines[['top','right']].set_visible(False)
        axis.margins(x=.012,y=.22)
    fig.suptitle('BTC perpetual  ·  16 November 2026',fontsize=16,weight='bold')
    fig.savefig(ROOT/'overlay.png',dpi=145)
    plt.close(fig)


def audit(d):
    frame=load_frame()
    assert len(d)==20160 and d.index.equals(frame.loc['2026-11-15':].index)
    for i in (201,3001,12020):
        row=d.iloc[i]
        px=frame.close.loc[:row.name].iloc[-20:]
        assert np.isclose(row.log20,np.polyfit(np.arange(20),np.log(px),1)[0]*10000,atol=1e-6)
        assert np.isclose(row.low_bps,10000*(row.next_low/row.close-1),atol=1e-7)
        assert np.isclose(row.high_bps,10000*(row.next_high/row.close-1),atol=1e-7)
    scores=pd.read_csv(ROOT/'scores.csv').query("fold=='final'")
    for row in scores.itertuples():
        key='_'.join([row.anchor,row.model,row.spec])
        if key+'_lo' in d:
            error=(d[[key+'_lo',key+'_hi']].to_numpy()-d[TARGETS].to_numpy())
            np.testing.assert_allclose(np.abs(error).mean(axis=0),[row.low_mae,row.high_mae],atol=1e-7)
    bands=pd.read_csv(ROOT/'bands.csv')
    key='close_quantile_ema10'
    cover=((d.low_bps>=d[key+'_q10lo']) & (d.high_bps<=d[key+'_q90hi'])).mean()
    np.testing.assert_allclose(cover,bands.query("anchor=='close' and spec=='ema10'").containment.iloc[0])
    tr=frame.loc[:'2026-11-14']
    x=tr[['width','ema10']].to_numpy()
    y=tr[TARGETS].to_numpy()
    coords=np.array([[10.,0.],[10.,1.]])
    for method in ('linear','quantile'):
        if method=='linear':
            p=LinearRegression().fit(x,y).predict(coords)
        else:
            p=np.column_stack([lin_quantile(x,y[:,j],coords,.5) for j in (0,1)])
        print(method,'center shift per +1 BPS EMA10 slope', np.diff(p.mean(axis=1))[0])
    print('Median realized width in final', (d.high_bps-d.low_bps).median())
    print('First two chart examples with prior close within outer 10% of prior bar')
    prev=d[['next_high','next_low','next_close']].shift(1)
    close_frac=(prev.next_close-prev.next_low)/(prev.next_high-prev.next_low)
    seg=d.loc['2026-11-16 14:30':'2026-11-16 15:14']
    print(seg.loc[close_frac.le(.1)|close_frac.ge(.9),['close','mid','low_bps','high_bps','close_fixed_zero_lo','close_fixed_zero_hi','mid_fixed_zero_lo','mid_fixed_zero_hi']].head(2).round(3))


if __name__=='__main__':
    data=pd.read_csv(ROOT/'holdout.csv.gz',index_col='target_time',parse_dates=True)
    audit(data)
    paired_results(data)
    conditional_results(data)
    overlay(data)
