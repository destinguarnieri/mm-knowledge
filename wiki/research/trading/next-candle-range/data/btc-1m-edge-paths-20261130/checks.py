"""Audit timing, counts, threshold sensitivity and uncertainty around the main contrast."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from body_match import greedy_disjoint
from edges import MAX_LEAD, PARTS, features, load, partition
from replicate import eth_frame


def reach_rows(d,split):
    # Direct price comparison using the old high and low. Avoid the signed path implementation.
    pos=(d.location>=.9).to_numpy()
    extreme=pos|(d.location<=.1).to_numpy()
    p=d[['high','low','close']].to_numpy()
    rows=[]
    for size,rule in [('large',d.ratio>=2),('small',d.ratio<.5)]:
        ids=np.flatnonzero(partition(d,split)&extreme&rule)
        for mode,which in [('all',ids),('disjoint',greedy_disjoint(ids))]:
            for k in (1,5,15):
                nh=np.max(np.stack([p[which+j,0] for j in range(1,k+1)]),axis=0)
                nl=np.min(np.stack([p[which+j,1] for j in range(1,k+1)]),axis=0)
                h,l,c=p[which].T
                for bps in (0,1):
                    # Relax by 1 BPS toward the candle interior as a sensitivity check.
                    touched_hi=nh>=h-c*bps/10000
                    touched_lo=nl<=l+c*bps/10000
                    far=np.where(pos[which],touched_lo,touched_hi)
                    near=np.where(pos[which],touched_hi,touched_lo)
                    frame=pd.DataFrame({'far_count':far,'near_count':near,'n':1},index=d.index[which])
                    for day,x in frame.groupby(frame.index.date):
                        rows.append(dict(split=split,size=size,mode=mode,lead=k,bps=bps,date=str(day),
                                         **x.sum().to_dict()))
    return rows


def interval(q):
    # Units are entire UTC source days, not the overlapping minute origins.
    counts=q.pivot(index='date',columns='size',values=['far_count','n']).fillna(0)
    days=len(counts)
    rng=np.random.default_rng(30112026)
    ix=rng.integers(0,days,size=(10000,days))
    shares={}
    for size in ['small','large']:
        k=counts['far_count',size].to_numpy()[ix].sum(axis=1)
        n=counts['n',size].to_numpy()[ix].sum(axis=1)
        shares[size]=k/np.maximum(n,1)
    return np.quantile(shares['small']-shares['large'],[.025,.5,.975])


def check(source,out):
    btc=features(load(source,out))
    # Truncating candles at a source close must reproduce each input at that time.
    for cutoff in ('2026-09-08 13:20','2026-11-16 14:30','2026-11-29 01:17'):
        pt=pd.Timestamp(cutoff,tz='UTC')
        partial=features(btc.loc[:pt,['high','low','close','open']].copy())
        cols=['atr1','atr14','location','ratio','fill','body_fraction','signed_fill','signed_body','relative_body','smoothed_body']
        np.testing.assert_allclose(partial.loc[pt,cols],btc.loc[pt,cols],atol=1e-8)
    a=btc.loc['2026-11-16 14:30'];n=btc.loc['2026-11-16 14:31']
    assert a.close==a.low and n.high>a.high and n.low<a.low
    eth=eth_frame(out)
    PARTS['eth']=('2026-11-15','2026-11-30')
    rows=[]
    for name in ['early','review','fresh','eth']:
        data=eth if name=='eth' else btc
        ids=np.flatnonzero(partition(data,name))
        assert data.index[ids[-1]+MAX_LEAD]<pd.Timestamp(PARTS[name][1],tz='UTC')
        rows+=reach_rows(data,name)
    reach=pd.DataFrame(rows)
    reach.to_csv(out/'reach_counts.csv',index=False)
    controls=pd.read_csv(out/'revisits_and_control.csv')
    replica=pd.read_csv(out/'eth_replication.csv')
    for (s,size,k),g in reach.query("mode=='all' and bps==0").groupby(['split','size','lead']):
        group='outer, '+size+' range'
        if s=='eth':
            ref=replica[(replica.group==group)&(replica.lead==k)&(replica['sample']=='all')].iloc[0]
            vals=[ref.near_touch,ref.far_touch]
        else:
            ref=controls[(controls.group==group)&(controls.lead==k)&(controls.split==s)].iloc[0]
            vals=[ref.near_ever_touch,ref.far_ever_touch]
        assert int(ref.n)==g.n.sum()
        np.testing.assert_allclose([g.near_count.sum()/g.n.sum(),g.far_count.sum()/g.n.sum()],vals,atol=1e-7)
    for s in ['early','review','eth']:
        q=reach.query("split==@s and mode=='all' and bps==0 and lead==5")
        print(s,'95% day-bootstrap interval for small minus large far-side five-bar reach:',np.round(interval(q)*100,1))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();check(args.source,args.out)
