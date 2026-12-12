"""Measure changes after the first bar and recheck body shape at matched edge distances."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from body_match import greedy_disjoint,outcomes
from edges import PARTS,features,groups,load,partition
from replicate import eth_frame


def edge_changes(d,ids,a,b):
    call=d.call.to_numpy()[ids]
    close=d.close.to_numpy()[ids]
    dh=(d.high.to_numpy()[ids+b]-d.high.to_numpy()[ids+a])*10000/close
    dl=(d.low.to_numpy()[ids+b]-d.low.to_numpy()[ids+a])*10000/close
    near=np.where(call>0,dh,-dl)
    far=np.where(call>0,dl,-dh)
    return dict(n=len(ids),near_bps=np.median(near),far_bps=np.median(far),
                near_positive=(near>0).mean(),far_positive=(far>0).mean(),
                near_tie=(near==0).mean(),far_tie=(far==0).mean(),
                both_positive=((near>0)&(far>0)).mean())


def shape_pairs(d,ids):
    # Scale the three calipers to unit length; Euclidean distance <= 1
    # enforces all three. Pair on source information, without reuse.
    rows=d.iloc[ids]
    atr=rows.atr14.to_numpy()*rows.close.to_numpy()/10000
    bull=rows.call.to_numpy()>0
    above=(rows.high-rows.close).to_numpy()/atr
    below=(rows.close-rows.low).to_numpy()/atr
    x=np.column_stack([np.where(bull,above,below)/.03,
                       np.where(bull,below,above)/.10,np.log(rows.atr14)/.15])
    full=np.flatnonzero(rows.body_fraction.to_numpy()>=.75)
    thin=np.flatnonzero(rows.body_fraction.to_numpy()<=.25)
    if min(len(full),len(thin))==0:return []
    dist,nei=cKDTree(x[full]).query(x[thin],k=list(range(1,min(8,len(full))+1)),distance_upper_bound=1)
    i,j=np.nonzero(np.isfinite(dist))
    pairs=[];used_f=set();used_t=set()
    for p in np.argsort(dist[i,j],kind='stable'):
        t=thin[i[p]]; f=full[nei[i[p],j[p]]]
        if f not in used_f and t not in used_t:
            pairs.append((ids[f],ids[t]))
            used_f.add(f);used_t.add(t)
    return pairs


def detailed(d,split):
    base=partition(d,split)
    rows=[];paired=[]
    for group in ['all','outer, small range','outer, large range']:
        ids=np.flatnonzero(base&groups(d)[group]&(d.call!=0))
        for sample,which in [('all',ids),('disjoint',greedy_disjoint(ids))]:
            for a,b in [(0,1),(1,2),(1,5),(5,15),(1,15)]+[(0,k) for k in range(2,16)]:
                rows.append(dict(split=split,group=group,sample=sample,start=a,end=b,**edge_changes(d,which,a,b)))
    origins=pd.DataFrame({'bar':np.arange(len(d)),'date':d.index.date,'call':d.call},index=d.index)
    for (day,side), grp in origins[base&(d.call!=0)&(d.dir!=0)].groupby(['date','call']):
        pairs=shape_pairs(d,grp.bar.to_numpy())
        if not pairs: continue
        f,t=np.asarray(pairs).T
        for h in (1,5,15):
            for name,ii in [('full',f),('thin',t)]:
                means=outcomes(d,ii,h).mean()
                paired.append(dict(split=split,date=str(day),side=side,body=name,lead=h,n=len(ii),**means.to_dict()))
    return rows,paired


def run(source,out):
    btc=features(load(source,out))
    eth=eth_frame(out)
    PARTS['eth']=('2026-11-15','2026-11-30')
    rows=[];paired=[]
    for s in ['early','review','fresh','eth']:
        v,w=detailed(eth if s=='eth' else btc,s)
        rows.extend(v);paired.extend(w)
    pd.DataFrame(rows).to_csv(out/'edge_changes.csv',index=False,float_format='%.8g')
    pd.DataFrame(paired).to_csv(out/'body_pairs.csv',index=False,float_format='%.8g')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();run(args.source,args.out)
