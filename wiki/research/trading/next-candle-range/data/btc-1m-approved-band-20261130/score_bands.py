"""Score previous close +/- ATR on the reviewed dates using original Binance prices.

Pass the original BTC 1m source bundle, and the ATR feature/model bundle, in that order.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from app.lib.indicators.volatility.atr_padded import ATR_P

OUT=Path(__file__).resolve().parent
START='2026-11-15'
END='2026-11-28'
# Inclusive boundaries in price units. A BTCUSDT tick in these archives is 0.10 USDT.
EPS=1e-8


def frame_from_source(source: Path) -> pd.DataFrame:
    parts=[]
    for item in json.loads((source/'sources.json').read_text()):
        path=source/'archive'/item['file']
        assert hashlib.sha256(path.read_bytes()).hexdigest()==item['sha256']
        parts.append(pd.read_csv(path))
    bars=pd.concat(parts,ignore_index=True)
    assert len(bars)==128160 and bars.open_time.diff().iloc[1:].eq(60000).all()
    h,l,c=(bars[col].to_numpy() for col in ['high','low','close'])
    f=pd.DataFrame({'close':c,'mid':(h+l)/2,'nextlo':bars.low.shift(-1),'nexthi':bars.high.shift(-1)})
    prev=np.r_[c[0],c[:-1]]
    tr=np.maximum(h,prev)-np.minimum(l,prev)
    for n in (1,14):
        f[f'atr{n}']=ATR_P(h,l,c,n)
        np.testing.assert_allclose(f[f'atr{n}'],pd.Series(tr).ewm(alpha=1/n,adjust=False).mean(),rtol=1e-12)
    f['zero']=0.
    for span,k in [(10,3),(200,3),(200,18),(200,42),(200,84),(1,20)]:
        series=bars.close.ewm(span=span,adjust=False).mean()
        x=np.arange(k)-(k-1)/2
        name='log20' if span==1 else f'ema{span}_{k}'
        f[name]=np.r_[np.full(k-1,np.nan),np.correlate(np.log(series),x,mode='valid')*10000/(x@x)]
    f.index=pd.to_datetime(bars.open_time,unit='ms',utc=True)+pd.Timedelta(minutes=1)
    return f


def metrics(f,low,high):
    assert len(f)>0 and np.all(high>=low)
    k=10000/f.close
    dlo=(low-f.nextlo)*k
    dhi=(high-f.nexthi)*k
    below=(f.nextlo<low-EPS)
    above=(f.nexthi>high+EPS)
    return dict(n=len(f),low_mae=dlo.abs().mean(),high_mae=dhi.abs().mean(),
                endpoint_mae=(dlo.abs()+dhi.abs()).mean()/2,
                center_mae=((dlo+dhi)/2).abs().mean(),width_mae=(dhi-dlo).abs().mean(),
                mean_width=((high-low)*k).mean(),actual_width=((f.nexthi-f.nextlo)*k).mean(),coverage=(~(below|above)).mean(),
                low_breach=below.mean(),high_breach=above.mean(),both_breach=(below&above).mean())


def score_fixed(f,rows,daily):
    for dates in [('val1','2026-11-01','2026-11-07'),('val2','2026-11-08','2026-11-14'),('final',START,END)]:
        fold,start,end=dates
        t=f.loc[start:end]
        for p in ('atr1','atr14'):
            for anchor in ('close','mid'):
                for slope in ('zero','ema10_3','ema200_3','log20','ema200_18','ema200_42','ema200_84'):
                    center=t[anchor]+t.close*t[slope]/10000
                    lo,hi=center-t[p],center+t[p]
                    key=dict(fold=fold,period=p,anchor=anchor,family='fixed',features=slope,kind='full ATR per side')
                    rows.append({**key,**metrics(t,lo,hi)})
                    if fold=='final' and anchor=='close':
                        for day,g in t.groupby(t.index.date):
                            daily.append({**key,'day':day,**metrics(g,lo.loc[g.index],hi.loc[g.index])})


def score_models(t,source,period,rows):
    folder=source/period
    saved=pd.read_csv(folder/'holdout.csv.gz',parse_dates=['target_time'],index_col='target_time')
    assert saved.index.equals(t.index) and len(saved)==20160
    np.testing.assert_allclose(saved.width,10000*t[period]/t.close,rtol=1e-8)
    np.testing.assert_allclose(saved.ema10,t.ema10_3,atol=1e-7)
    selected=pd.read_csv(folder/'selection.csv')
    for rec in selected.itertuples():
        for spec in dict.fromkeys([rec.spec,'range']):
            key=f'{rec.anchor}_{rec.model}_{spec}'
            def price(suffix):
                return t.close*(1+saved[key+'_'+suffix]/10000)
            lo,hi=price('lo'),price('hi')
            meta=dict(fold='final',period=period,anchor=rec.anchor,family=rec.model,
                      features=spec,validation_selected=spec==rec.spec)
            rows.append({**meta,'kind':'fitted endpoints',**metrics(t,lo,hi)})
            center=(lo+hi)/2
            rows.append({**meta,'kind':'fitted center, full ATR per side',
                         **metrics(t,center-t[period],center+t[period])})
            if rec.model=='quantile':
                outerlo,outerhi=price('q10lo'),price('q90hi')
                rows.append({**meta,'kind':'outer quantiles',**metrics(t,outerlo,outerhi)})
                # Same fitted outer width, centered on the most recent close.
                half=(outerhi-outerlo)/2
                rows.append({**meta,'kind':'outer width centered on close',**metrics(t,t.close-half,t.close+half)})


def calibration_and_regimes(f,rows):
    # Freeze the 80% multiplier using only the two validation weeks.
    val=f.loc['2026-11-01':'2026-11-14']
    t=f.loc[START:END]
    reach=np.maximum(val.close-val.nextlo,val.nexthi-val.close)
    conditional=[]
    labels=pd.cut(t.atr1/t.atr14,[-np.inf,.5,1,2,np.inf],
                  labels=['up to 0.5x','0.5x to 1x','1x to 2x','above 2x'])
    for p in ('atr1','atr14'):
        multiple=(reach/val[p]).quantile(.8,interpolation='higher')
        rows.append(dict(fold='final',period=p,anchor='close',family='calibrated symmetric',
                         features='range',kind='80% validation coverage',atr_multiplier=multiple,
                         **metrics(t,t.close-multiple*t[p],t.close+multiple*t[p])))
        for label,g in t.groupby(labels,observed=True):
            conditional.append(dict(relative_current_true_range=label,period=p,
                **metrics(g,g.close-g[p],g.close+g[p])))
    pd.DataFrame(conditional).to_csv(OUT/'regimes.csv',index=False)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('atr_source',type=Path)
    args=parser.parse_args()
    f=frame_from_source(args.source)
    rows,daily=[],[]
    score_fixed(f,rows,daily)
    t=f.loc[START:END]
    for p in ('atr1','atr14'):
        score_models(t,args.atr_source,p,rows)
    calibration_and_regimes(f,rows)
    result=pd.DataFrame(rows)
    np.testing.assert_allclose(result.coverage,1-result.low_breach-result.high_breach+result.both_breach)
    result.to_csv(OUT/'scores.csv',index=False)
    pd.DataFrame(daily).to_csv(OUT/'daily.csv',index=False)
    actual=10000*(t.nexthi-t.nextlo)/t.close
    for p in ('atr1','atr14'):
        width=2*t[p]/t.close*10000
        print(p,'actual mean width',actual.mean(),'correlation',width.corr(actual))
    r=t.loc['2026-11-16 14:31:00+00:00']
    np.testing.assert_allclose([r.close-r.atr1,r.close+r.atr1,r.close-r.atr14,r.close+r.atr14],
                               [64197.60,64592.60,64312.98,64477.22],atol=0.005,rtol=0)


if __name__=='__main__':
    main()
