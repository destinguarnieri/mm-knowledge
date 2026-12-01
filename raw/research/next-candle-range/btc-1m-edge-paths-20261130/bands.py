"""Test whether body and range history improves endpoint uncertainty bands."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from edges import features, input_sets, load, partition


def history(d):
    # Directional travel as a fraction of the total range printed in five source bars.
    travel=(d.close-d.open).rolling(5).sum()
    d['body_balance_5']=travel/d.span.rolling(5).sum().replace(0,np.nan)
    # Count recent above-baseline ranges separately from directional travel.
    d['large_share_5']=(d.ratio>1).rolling(5).mean()
    return d


def band_scores(d, actual, bounds, split, h, name):
    # Standard 0.10/0.90 marginal endpoint pinball scores. Joint coverage is measured.
    low,high=bounds[:,0],bounds[:,1]
    yl,yh=actual[:,0],actual[:,1]
    residual=actual-bounds
    loss=np.maximum([.1,.9]*residual, np.array([-.9,-.1])*residual)
    metrics=pd.DataFrame(dict(pin_low=loss[:,0],pin_high=loss[:,1],width=high-low,
        covered=(yl>=low-1e-8)&(yh<=high+1e-8),inverted=low>high),index=d.index)
    daily=metrics.resample('D').mean()
    daily['n']=metrics.resample('D').size()
    daily['date'] = daily.index.strftime('%Y-%m-%d')
    daily['split'],daily['lead'],daily['spec']=split,h,name
    return daily


def compare(d, labels, out):
    train=partition(d,'train')
    tests={s:np.flatnonzero(partition(d,s)) for s in labels}
    sets=input_sets()
    specs={'ATR + location':sets['ATR + location'], '+ body + ratio':sets['+ body + ratio'],
           '+ 5-bar history':sets['+ body + ratio']+['body_balance_5','large_share_5']}
    records=[]
    for h in (1,5,15):
        y=(d[['low','high']].shift(-h).sub(d.close,axis=0)).div(d.close,axis=0)*10000
        for name,cols in specs.items():
            predictions={s:np.empty((len(ids),2)) for s,ids in tests.items()}
            for j,q in enumerate((.1,.9)):
                model=HistGradientBoostingRegressor(loss='quantile',quantile=q,learning_rate=.08,
                    max_iter=70,max_leaf_nodes=8,min_samples_leaf=100,l2_regularization=.1,
                    early_stopping=False,random_state=42)
                model.fit(d.loc[train,cols], y.loc[train].iloc[:,j])
                for s,ids in tests.items():
                    predictions[s][:,j]=model.predict(d.iloc[ids][cols])
            for s,ids in tests.items():
                records.append(band_scores(d.iloc[ids],y.iloc[ids].to_numpy(),predictions[s],s,h,name))
    pd.concat(records).to_csv(out/'bands_by_day.csv',index=False,float_format='%.9g')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--fresh',action='store_true')
    args=p.parse_args()
    data=history(features(load(args.source,args.out)))
    compare(data,['early','review']+(['fresh'] if args.fresh else []),args.out)
