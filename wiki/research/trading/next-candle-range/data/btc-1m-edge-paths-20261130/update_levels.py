"""Reprice the chance of reaching a fixed old level after observing part of its path."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from edges import PARTS,features,load,partition
from edge_probabilities import prepare,estimates
from replicate import eth_frame


def assess(d,ids,tick,side,h,u,cuts,train):
    first=prepare(d,ids,u,side,cuts,tick)
    later=prepare(d,ids,h,side,cuts,tick)
    unresolved=first.truth.to_numpy()==0
    ids=ids[unresolved]
    first=first.iloc[np.flatnonzero(unresolved)]
    later=later.iloc[np.flatnonzero(unresolved)]
    assert first.index.equals(later.index)
    new=prepare(d,ids+u,h-u,side,cuts,tick)
    sign=1 if side=='high' else -1
    old_level=d[side].to_numpy()[ids]
    now=d.close.to_numpy()[ids+u]
    atr=d.atr14.to_numpy()[ids+u]*now/10000
    # The referenced level is ALWAYS the original candle's own high/low.
    new['threshold']=(sign*(old_level-now)-tick*.5)/atr
    assert np.all(new.threshold>=0)
    y=later.truth.to_numpy()
    # Independent check using only the remaining bars.
    px=d[side].to_numpy()
    hits=np.logical_or.reduce([sign*(px[ids+k]-old_level)>=-1e-8 for k in range(u+1,h+1)])
    assert np.array_equal(hits,y)
    p_early=estimates(train[u],first)['+ range regime']
    p_full=estimates(train[h],later)['+ range regime']
    assert np.min(p_full-p_early)>-1e-10
    training_unhit=train[u].truth.to_numpy()==0
    base=train[h].truth.to_numpy()[training_unhit].mean()
    stale=np.full(len(ids),base)
    ok=1-p_early>1e-10
    np.divide(p_full-p_early,1-p_early,out=stale,where=ok)
    current=estimates(train[h-u],new)
    evaluated={'Unreached training rate':np.full(len(ids),base),'Frozen conditional':stale,
               'Refresh distance':current['Distance / ATR'],'Refresh range regime':current['+ range regime'],
               'Refresh with body':current['+ candle body']}
    rows=[]
    for name,probs in evaluated.items():
        assert np.all((probs>=-1e-10)&(probs<=1+1e-10))
        frame=pd.DataFrame(dict(prob=probs,observed=y,bs=(probs-y)**2,
                                fallback=np.where(name=='Frozen conditional',~ok,False)),index=first.index)
        for dt,g in frame.groupby(frame.index.date):
            rows.append(dict(spec=name,date=str(dt),n=len(g),fallback_n=int(g.fallback.sum()),
                             bs=g.bs.mean(),observed=g.observed.mean(),prob=g.prob.mean()))
    return rows


def run(source,out):
    btc=features(load(source,out));eth=eth_frame(out)
    PARTS['eth']=('2026-11-15','2026-11-30')
    tr=np.flatnonzero(partition(btc,'train'))
    cuts=np.unique(btc.atr14.iloc[tr].quantile([.1,.25,.5,.75,.9]).to_numpy())
    scores=[]
    for h,u in [(5,1),(15,5)]:
        for side in ('high','low'):
            train={k:prepare(btc,tr,k,side,cuts,.1) for k in [h,u,h-u]}
            for s in ['early','review','fresh','eth']:
                d=eth if s=='eth' else btc
                ids=np.flatnonzero(partition(d,s))
                rows=assess(d,ids,.01 if s=='eth' else .1,side,h,u,cuts,train)
                scores.extend(dict(split=s,edge=side,horizon=h,elapsed=u,**row) for row in rows)
    pd.DataFrame(scores).to_csv(out/'updated_level_scores.csv',index=False,float_format='%.9g')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();run(args.source,args.out)
