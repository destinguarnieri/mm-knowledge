"""Score forecasts that BTC or ETH revisits the old high or low within a fixed horizon."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from edges import PARTS,features,load,partition
from replicate import eth_frame


def prepare(d,ids,h,side,volcuts,tick):
    close=d.close.to_numpy()[ids]
    atr=d.atr14.to_numpy()[ids]*close/10000
    px=d[side].to_numpy()
    sign=1 if side=='high' else -1
    limit=sign*(px[ids]-close)
    moves=[sign*(px[ids+k]-close) for k in range(1,h+1)]
    excursion=np.maximum.reduce(moves)
    # Convert a discrete touch boundary into a continuous cutoff for the scaled
    # historical excursions. Actual outcome is always judged on the price grid.
    threshold=(limit-tick*.5)/atr
    truth=(excursion>=limit-1e-8).astype(float)
    vol=np.searchsorted(volcuts,d.atr14.to_numpy()[ids])
    ratio=np.searchsorted([.5,1,1.5,2,3],d.ratio.to_numpy()[ids],side='right')
    regime=vol*6+ratio
    frac=d.body_fraction.to_numpy()[ids]
    strength=np.where(np.isnan(frac),3,np.searchsorted([.25,.75],frac))
    orient=(d.dir.to_numpy()[ids]*sign+1).astype(int)
    shape=regime*12+strength*3+orient
    return pd.DataFrame(dict(excursion=excursion/atr,threshold=threshold,truth=truth,
                             vol=vol,ratio=ratio,regime=regime,shape=shape),index=d.index[ids])


def pooled_probability(train, test, condition, parent):
    scores=parent.copy()
    distrib={k:np.sort(g.excursion.to_numpy()) for k,g in train.groupby(condition)}
    for key,ii in test.groupby(condition).indices.items():
        observed=distrib.get(key)
        if observed is None:continue
        counts=len(observed)-np.searchsorted(observed,test.threshold.to_numpy()[ii],side='left')
        scores[ii]=(counts+100*parent[ii])/(len(observed)+100)
    return scores


def estimates(train,test):
    bank=np.sort(train.excursion.to_numpy())
    base=np.full(len(test),train.truth.mean())
    distance=1-np.searchsorted(bank,test.threshold,side='left')/len(bank)
    volatility=pooled_probability(train,test,'vol',distance)
    ratio_only=pooled_probability(train,test,'ratio',distance)
    regime=pooled_probability(train,test,'regime',volatility)
    body=pooled_probability(train,test,'shape',regime)
    return {'Training rate':base,'Distance / ATR':distance,'+ volatility':volatility,'+ ratio only':ratio_only,'+ range regime':regime,'+ candle body':body}


def replay(source,out):
    btc=features(load(source,out))
    eth=eth_frame(out)
    PARTS['eth']=('2026-11-15','2026-11-30')
    train_ids=np.flatnonzero(partition(btc,'train'))
    cuts=np.unique(btc.atr14.iloc[train_ids].quantile([.1,.25,.5,.75,.9]).to_numpy())
    daily=[];cal=[]
    for h in (1,5,15):
        for side in ('high','low'):
            train=prepare(btc,train_ids,h,side,cuts,.1)
            for split in ['early','review','fresh','eth']:
                d=eth if split=='eth' else btc
                test=prepare(d,np.flatnonzero(partition(d,split)),h,side,cuts,.01 if split=='eth' else .1)
                for spec,probs in estimates(train,test).items():
                    assert np.all((probs>=0)&(probs<=1))
                    detail=pd.DataFrame(dict(prob=probs,obs=test.truth,bs=(probs-test.truth)**2),index=test.index)
                    g=detail.resample('D')
                    s=g.mean();s['n']=g.size();s['date']=s.index.strftime('%Y-%m-%d')
                    s['split'],s['lead'],s['edge'],s['spec']=split,h,side,spec
                    daily.append(s)
                    for bin_id,path in detail.groupby(np.minimum((probs*5).astype(int),4)):
                        cal.append(dict(split=split,lead=h,edge=side,spec=spec,bin_low=bin_id/5,n=len(path),
                                        mean_prediction=path.prob.mean(),observed=path.obs.mean()))
    pd.concat(daily).to_csv(out/'touch_scores_by_day.csv',index=False,float_format='%.9g')
    pd.DataFrame(cal).to_csv(out/'touch_calibration.csv',index=False,float_format='%.9g')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();replay(args.source,args.out)
