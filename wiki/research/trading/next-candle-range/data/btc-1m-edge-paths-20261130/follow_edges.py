"""Fixed-origin paths, edge revisits and a volatility-matched geometric control."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from edges import MAX_LEAD, features, groups, load, partition


def make_strata(d):
    # Learn boundaries on the training period alone. ATR and ratio are known at the source close.
    train=d.loc[partition(d,'train')]
    cuts=np.unique(train.atr14.quantile([.1,.25,.5,.75,.9]).to_numpy())
    vol=np.searchsorted(cuts,d.atr14)
    ratio=np.searchsorted([.5,1,1.5,2,3],d.ratio,side='right')
    return vol*6+ratio


def sample_paths(d, indices, strata):
    # Draw entire paired high/low paths from earlier dates in the same regime.
    # Preserve each evaluation candle's start geometry, close price, ATR and tick.
    # Pairing the two edges and all horizons preserves their underlying dependence.
    rng=np.random.default_rng(20261130)
    analog=np.empty((len(indices),256),dtype='int32')
    train=partition(d,'train')
    for key in np.unique(strata[indices]):
        pool=np.flatnonzero(train&(strata==key))
        assert len(pool)>=30
        rows=np.flatnonzero(strata[indices]==key)
        analog[rows]=rng.choice(pool,size=(len(rows),analog.shape[1]))
    return analog


def edge_events(calls, high, low, future_high, future_low):
    bull=calls>0
    near_extension=np.where(bull, future_high>high, future_low<low)
    far_follow=np.where(bull, future_low>low, future_high<high)
    near_touch=np.where(bull, future_high>=high, future_low<=low)
    far_touch=np.where(bull, future_low<=low, future_high>=high)
    return np.stack([near_extension,far_follow,near_extension&far_follow,(future_high<high)&(future_low>low),near_touch,far_touch],axis=-1)


def path_table(d, split, all_masks, strata):
    ids=np.flatnonzero(partition(d,split))
    analogs=sample_paths(d,ids,strata)
    hi,lo,close=[d[k].to_numpy() for k in ('high','low','close')]
    atr=d.atr14.to_numpy()*close/10000
    direction=d.call.to_numpy()
    records=[]
    for start in range(0,len(ids),512):
        idx=ids[start:start+512]
        donors=analogs[start:start+512]
        # Tick-price integers for stable strict extension and inclusive touch tests.
        upper=np.rint(hi[idx]*10)
        lower=np.rint(lo[idx]*10)
        call=direction[idx]
        real_touch=np.zeros((len(idx),2),dtype=bool)
        sim_touch=np.zeros((len(idx),donors.shape[1],2),dtype=bool)
        for lead in range(1,MAX_LEAD+1):
            actual=edge_events(call,upper,lower,np.rint(hi[idx+lead]*10),np.rint(lo[idx+lead]*10))
            real_touch|=actual[:,4:]
            q=close[idx,None]
            factor=atr[idx,None]/atr[donors]
            h=np.rint(10*(q+(hi[donors+lead]-close[donors])*factor))
            l=np.rint(10*(q+(lo[donors+lead]-close[donors])*factor))
            sim=edge_events(call[:,None],upper[:,None],lower[:,None],h,l)
            sim_touch|=sim[:,:,4:]
            obs=np.column_stack([actual[:,:4],real_touch]).astype(float)
            expected=np.column_stack([sim[:,:,:4].mean(axis=1),sim_touch.mean(axis=1)])
            for name,mask in all_masks.items():
                use=mask[idx] & (call!=0)
                if not use.any(): continue
                records.append([name,lead,use.sum(),*obs[use].sum(axis=0),*expected[use].sum(axis=0)])
    names=['near_extend','far_follow','both_follow','inside','near_ever_touch','far_ever_touch']
    cols=['group','lead','n']+names+['null_'+q for q in names]
    df=pd.DataFrame(records,columns=cols).groupby(['group','lead'],as_index=False).sum()
    for c in cols[3:]: df[c]/=df.n
    df['split']=split
    return df


def checks(d, labels, out):
    masks={k:np.asarray(v) for k,v in groups(d).items()}
    # Close near an extreme and range ratio alone already encode geometry. Compare
    # further splits by body shape and direction within those same conditions.
    outer=masks['close outer 10%']
    large=masks['ratio >=2']
    masks.update({
        'outer large, top close': outer&large&(d.call.to_numpy()>0),
        'outer large, bottom close': outer&large&(d.call.to_numpy()<0),
        'outer large, full body': outer&large&masks['full body'],
        'outer large, thin body': outer&large&masks['thin body'],
    })
    df=pd.concat([path_table(d,s,masks,make_strata(d)) for s in labels],ignore_index=True)
    df.to_csv(out/'revisits_and_control.csv',index=False,float_format='%.8g')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path); parser.add_argument('out',type=Path)
    parser.add_argument('--fresh',action='store_true')
    args=parser.parse_args()
    data=features(load(args.source,args.out))
    for key in ['open','high','low','close']:
        assert np.allclose(data[key]*10,np.rint(data[key]*10),rtol=0,atol=1e-7)
    blocks=['early','review']+(['fresh'] if args.fresh else [])
    checks(data,blocks,args.out)
