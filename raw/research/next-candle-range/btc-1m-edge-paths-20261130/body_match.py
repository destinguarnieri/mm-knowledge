"""Check body shape given similar close placement, range ratio and volatility."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from edges import MAX_LEAD, features, groups, load, partition


def greedy_disjoint(indices):
    keep=[]
    next_allowed=-1
    for i in indices:
        if i>=next_allowed:
            keep.append(i)
            next_allowed=i+MAX_LEAD+1
    return np.asarray(keep,dtype=int)


def outcomes(d,idx,h):
    r=d.iloc[idx]
    future=d.iloc[idx+h]
    pos=r.call.to_numpy()>0
    nh,nl=future.high.to_numpy(),future.low.to_numpy()
    hi,lo=r.high.to_numpy(),r.low.to_numpy()
    close=r.close.to_numpy()
    far=np.where(pos,nl>lo,nh<hi)
    near=np.where(pos,nh>hi,nl<lo)
    midhit=np.sign(np.round(nh+nl-hi-lo,6))==r.call.to_numpy()
    unit=r.atr14.to_numpy()*close/10000
    forward=np.where(pos,nh-close,close-nl)/unit
    adverse=np.where(pos,close-nl,nh-close)/unit
    return pd.DataFrame(dict(forward_atr=forward,adverse_atr=adverse,
        forward_half=(forward>=.5),adverse_half=(adverse>=.5),
        width_atr=(nh-nl)/unit,near=near,far=far,both=near&far,inside=(nh<hi)&(nl>lo),
        mid_correct=midhit,mid_moving=(np.round(nh+nl-hi-lo,6)!=0),
        signed_close_bps=(future.close.to_numpy()-close)/close*10000*r.call.to_numpy(),
        width_bps=(nh-nl)/close*10000))


def matched(d,split,day_cut,volcuts):
    # Standardize to a common distribution over both source groups' overlap.
    vol=np.searchsorted(volcuts,d.atr14)
    ratio=np.searchsorted([.5,1,2],d.ratio,side='right')
    closeness=np.searchsorted([.25,.5,.75,.9,.99],d.closeness)
    state=(((vol*4+ratio)*6+closeness)*2+(d.call>0)).astype(int)
    rows=[]
    for variable in ('body_fraction','fill'):
        values=d[variable]
        exposed=values>=.75
        mask=partition(d,split)&(d.call!=0)&(d.dir!=0)&(exposed|(values<=.25))
        ids=np.flatnonzero(mask)
        for h in (1,5,15):
            frame=outcomes(d,ids,h)
            frame['stratum']=state.iloc[ids].to_numpy()
            frame['full']=exposed.iloc[ids].to_numpy()
            frame['day']=d.index[ids].strftime('%Y-%m-%d') if day_cut else 'pooled'
            for day,group in frame.groupby('day'):
                sums=group.groupby(['stratum','full']).sum(numeric_only=True)
                counts=group.groupby(['stratum','full']).size().unstack(fill_value=0)
                if len(counts.columns)<2: continue
                w=counts.min(axis=1)
                w=w[w>0]
                if len(w)==0: continue
                for strength in [False,True]:
                    agg=sums.xs(strength,level='full').loc[w.index].div(counts.loc[w.index,strength],axis=0)
                    standardized=agg.mul(w,axis=0).sum()/w.sum()
                    rows.append(dict(split=split,day=day,feature=variable,high=strength,lead=h,
                                     matched_weight=int(w.sum()),unmatched_n=int((group.full==strength).sum()),**standardized))
    return rows


def sensitivity(d,blocks,out):
    tr=d.loc[partition(d,'train')]
    volcuts=tr.atr14.quantile([1/3,2/3]).to_numpy()
    match=[]; rows=[]
    for split in blocks:
        for separate in [False,True]:
            match.extend(matched(d,split,separate,volcuts))
        for group in ['outer, large range','middle, large range','outer, small range']:
            mask=np.asarray(groups(d)[group]) & partition(d,split) & (d.call.to_numpy()!=0)
            all_ids=np.flatnonzero(mask)
            for subset,ids in [('all',all_ids),('disjoint',greedy_disjoint(all_ids))]:
                for h in (1,5,15):
                    sample=outcomes(d,ids,h)
                    sample['date']=d.index[ids].strftime('%Y-%m-%d')
                    for day,q in sample.groupby('date'):
                        rows.append(dict(split=split,group=group,sample=subset,lead=h,date=day,n=len(q),
                                         **q.mean(numeric_only=True).to_dict()))
    pd.DataFrame(rows).to_csv(out/'sensitivity_by_day.csv',index=False,float_format='%.8g')
    pd.DataFrame(match).to_csv(out/'body_matched.csv',index=False,float_format='%.8g')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--fresh',action='store_true')
    args=p.parse_args()
    data=features(load(args.source,args.out))
    sensitivity(data,['early','review']+(['fresh'] if args.fresh else []),args.out)
