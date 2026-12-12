"""Offline BTC 1m endpoint paths. Run with mm_v04/backend on PYTHONPATH."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from app.lib.indicators.volatility.candle_body import candle_body_stats
from app.lib.indicators.volatility.range_ratio import range_ratio
from app.lib.indicators.volatility.atr_padded import ATR_P

MAX_LEAD = 15
PARTS = {
    'train': ('2026-09-02','2026-11-01'),
    'early': ('2026-11-01','2026-11-15'),
    'review': ('2026-11-15','2026-11-29'),
    'fresh': ('2026-11-29','2026-11-30'),
}
FILE = 'BTCUSDT-1m-2026-11-29.zip'
HASH = '8db46196fd70665002c8b7ef8f341f38b8b749bbb58e292d85bd793fa1dcdc24'
URL = 'https://data.binance.vision/data/futures/um/daily/klines/BTCUSDT/1m/' + FILE


def load(source: Path, out: Path):
    manifest = json.loads((source / 'sources.json').read_text())
    paths = [(source / 'archive' / row['file'], row['sha256']) for row in manifest] + [(out / FILE, HASH)]
    dfs = []
    for path, checksum in paths:
        assert hashlib.sha256(path.read_bytes()).hexdigest() == checksum
        dfs.append(pd.read_csv(path, usecols=['open_time','open','high','low','close']))
    d = pd.concat(dfs, ignore_index=True)
    d.index = pd.to_datetime(d.pop('open_time'), unit='ms', utc=True)
    assert len(d) == 129600 and np.all(np.diff(d.index.asi8) == pd.Timedelta('1min').value)
    assert ((d.low <= d[['open','close']].min(axis=1)) & (d.high >= d[['open','close']].max(axis=1))).all()
    return d


def features(d):
    ohlc = {k[0]: d[k].to_numpy() for k in ['open','high','low','close']}
    body = candle_body_stats(ohlc, length=20, smooth_length=3)
    rr = range_ratio(ohlc, lookback=20, range_mode='True Range', direction_mode='Candle Body')
    d['span'] = d.high-d.low
    d['location'] = ((d.close-d.low)/d.span.replace(0,np.nan)).round(10)
    d['ratio'] = rr['range_ratio']
    d['dir'] = rr['bar_direction']
    d['fill'] = body['directional_body_fill'].round(10)
    d['body_fraction'] = body['body_to_range'].round(10)
    d['signed_fill'] = d.dir*d['fill']
    d['signed_body'] = d.dir*d.body_fraction
    d['relative_body'] = body['relative_body_size']
    d['smoothed_body'] = body['body_to_range_ema']
    d['atr1'] = rr['current_range']/d.close*10000
    d['atr14'] = ATR_P(ohlc['h'],ohlc['l'],ohlc['c'],14)/d.close*10000
    d['call'] = np.sign((2*d.close-d.high-d.low).round(6))
    d['closeness'] = ((d.location-.5).abs()*2).round(10)
    return d


def partition(d, label):
    start,end = (pd.Timestamp(x,tz='UTC') for x in PARTS[label])
    return (d.index>=start) & (d.index+pd.Timedelta(minutes=MAX_LEAD)<end)


def groups(d):
    return {
        'all': np.ones(len(d),dtype=bool),
        'ratio <0.5': d.ratio<.5,
        'ratio 0.5–1': (d.ratio>=.5)&(d.ratio<1),
        'ratio 1–2': (d.ratio>=1)&(d.ratio<2),
        'ratio >=2': d.ratio>=2,
        'thin body': d.body_fraction<=.25,
        'full body': d.body_fraction>=.75,
        'close outer 10%': d.closeness>=.8,
        'middle, large range': (d.closeness<=.2)&(d.ratio>=2),
        'middle, small range': (d.closeness<=.2)&(d.ratio<.5),
        'outer, full body': (d.closeness>=.8)&(d.body_fraction>=.75),
        'outer, thin body': (d.closeness>=.8)&(d.body_fraction<=.25),
        'outer, small range': (d.closeness>=.8)&(d.ratio<.5),
        'outer, large range': (d.closeness>=.8)&(d.ratio>=2),
        'outer, aligned body': (d.closeness>=.8)&(d.dir==d.call),
        'outer, opposing body': (d.closeness>=.8)&(d.dir==-d.call),
    }


def path_stats(d, ids, h):
    now = d.iloc[ids]
    future = d.iloc[ids+h]
    hi,lo,cl = [now[k].to_numpy() for k in ('high','low','close')]
    nh,nl = future.high.to_numpy(),future.low.to_numpy()
    call = now.call.to_numpy()
    up,down = (nh>hi)&(nl>lo),(nh<hi)&(nl<lo)
    wide,narrow = (nh>hi)&(nl<lo),(nh<hi)&(nl>lo)
    delta_mid = np.sign(np.round(nh+nl-hi-lo,6))
    eligible = delta_mid!=0
    valid = call!=0
    pos = call>0
    near = np.where(pos, nh-hi, lo-nl)*10000/cl
    far = np.where(pos, nl-lo, hi-nh)*10000/cl
    return dict(n=len(now), n_call=valid.sum(), n_mid=eligible.sum(),
                both_up=up.mean(), both_down=down.mean(), outside=wide.mean(), inside=narrow.mean(),
                tied=(~(up|down|wide|narrow)).mean(),
                mid_hit=(delta_mid[eligible]==call[eligible]).mean(),
                both_with_call=(np.where(pos,up,down))[valid].mean(),
                near_extended=(near[valid]>0).mean(), far_followed=(far[valid]>0).mean(),
                near_move_median=np.median(near[valid]),far_move_median=np.median(far[valid]),
                signed_close_med=np.median((future.close.to_numpy()-cl)[valid]*call[valid]/cl[valid]*10000),
                width_bps=np.median(10000*(nh-nl)/cl),
                width_change_med=np.median(((nh-nl)-(hi-lo))*10000/cl))


def cohorts(d, labels, out):
    records=[]
    for split in labels:
        for name, group in groups(d).items():
            ids=np.flatnonzero(partition(d,split)&group)
            if len(ids)>0:
                for h in range(1,MAX_LEAD+1):
                    records.append(dict(split=split,group=name,lead=h,**path_stats(d,ids,h)))
    pd.DataFrame(records).to_csv(out/'cohorts.csv',index=False,float_format='%.8g')


def input_sets():
    anchor=['atr1','atr14','location']
    body=['signed_fill','signed_body','relative_body','smoothed_body']
    return {'ATR': anchor[:2], 'ATR + location':anchor, '+ ratio':anchor+['ratio'],
            '+ body':anchor+body, '+ body + ratio':anchor+body+['ratio']}


def predict(d, labels, out):
    tr = partition(d,'train')
    tests={s:np.flatnonzero(partition(d,s)) for s in labels}
    records=[]
    for h in (1,5,15):
        for edge in ('low','high'):
            y=10000*(d[edge].shift(-h)-d.close)/d.close
            for name,cols in input_sets().items():
                model=HistGradientBoostingRegressor(loss='absolute_error',learning_rate=.08,max_iter=70,
                    max_leaf_nodes=8,min_samples_leaf=100,l2_regularization=.1,early_stopping=False,random_state=42)
                model.fit(d.loc[tr,cols], y[tr])
                for split, ids in tests.items():
                    predicted=model.predict(d.iloc[ids][cols])
                    err=np.abs(predicted-y.iloc[ids].to_numpy())
                    by_day=pd.Series(err,index=d.index[ids]).resample('D').agg(['count','mean'])
                    for day,v in by_day.iterrows():
                        records.append(dict(split=split,date=str(day.date()),edge=edge,lead=h,spec=name,n=int(v['count']),mae=v['mean']))
    pd.DataFrame(records).to_csv(out/'models_by_day.csv',index=False,float_format='%.9g')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--fresh',action='store_true',help='Include the reserved final day')
    p.add_argument('--models',action='store_true')
    args=p.parse_args()
    data=features(load(args.source,args.out))
    blocks=['early','review']+(['fresh'] if args.fresh else [])
    cohorts(data,blocks,args.out)
    if args.models:
        predict(data,blocks,args.out)
