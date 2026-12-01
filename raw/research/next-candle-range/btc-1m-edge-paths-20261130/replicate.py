"""Apply the fixed descriptive BTC definitions to ETH; first day supplies warmup."""
import argparse
from pathlib import Path
import hashlib,json

import numpy as np
import pandas as pd
from body_match import matched,greedy_disjoint
from edges import PARTS, MAX_LEAD, features, groups, load, partition, path_stats


def eth_frame(out):
    frames=[]
    for row in json.loads((out/'eth'/'sources.json').read_text()):
        f=out/'eth'/row['file']
        assert hashlib.sha256(f.read_bytes()).hexdigest()==row['sha256']
        frames.append(pd.read_csv(f,usecols=['open_time','open','high','low','close']))
    d=pd.concat(frames,ignore_index=True)
    d.index=pd.to_datetime(d.pop('open_time'),unit='ms',utc=True)
    assert len(d)==23040 and np.all(np.diff(d.index.asi8)==pd.Timedelta('1min').value)
    assert ((d.low<=d[['open','close']].min(axis=1)) & (d.high>=d[['open','close']].max(axis=1))).all()
    return features(d)


def touches(d,ids,h):
    high,low=d.high.to_numpy(),d.low.to_numpy()
    touched_high=np.maximum.reduce([high[ids+k] for k in range(1,h+1)])>=high[ids]
    touched_low=np.minimum.reduce([low[ids+k] for k in range(1,h+1)])<=low[ids]
    bull=d.call.to_numpy()[ids]>0
    valid=d.call.to_numpy()[ids]!=0
    return dict(n_touch=valid.sum(),near_touch=np.where(bull,touched_high,touched_low)[valid].mean(),
                far_touch=np.where(bull,touched_low,touched_high)[valid].mean())


def replica(source,out):
    d=eth_frame(out)
    btc=features(load(source,out))
    cuts=btc.loc[partition(btc,'train'),'atr14'].quantile([1/3,2/3]).to_numpy()
    PARTS['eth']=('2026-11-15','2026-11-30')
    mask=partition(d,'eth')
    results=[]
    for name,g in groups(d).items():
        all_ids=np.flatnonzero(mask&g)
        for subset,ids in [('all',all_ids),('disjoint',greedy_disjoint(all_ids))]:
            for h in (1,5,15):
                stats=path_stats(d,ids,h)
                results.append(dict(group=name,sample=subset,lead=h,**stats,**touches(d,ids,h)))
    pd.DataFrame(results).to_csv(out/'eth_replication.csv',index=False,float_format='%.8g')
    match=matched(d,'eth',False,cuts)+matched(d,'eth',True,cuts)
    pd.DataFrame(match).to_csv(out/'eth_matched.csv',index=False,float_format='%.8g')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args()
    replica(args.source,args.out)
