"""Pass the original BTC 1m pilot folder. Add mm_v04/backend and XGBoost to PYTHONPATH."""
from pathlib import Path
import argparse
import importlib.util
import numpy as np
import pandas as pd

from fit_audit import OUT, SPEEDS, features, load

DUAL=['atr1','atr14']
SPECS={'ATR1':['atr1'],'ATR14':['atr14'],'both':DUAL,'fast':DUAL+['fast'],
       'less_smoothing':DUAL+['raw3'], 'accel_only':DUAL+['accel'],
       'fast_accel':DUAL+['fast','accel'], 'fast_accel3':DUAL+['fast','accel3'], 'fast_fit':DUAL+['fast','fit_fast','weighted_fast'],
       'blend':DUAL+['blend'], 'three_slopes':DUAL+['fast','medium','slow'],
       'all':DUAL+['fast','medium','slow','accel','fit_fast','weighted_fast'],
       'one_bar_return':DUAL+['ret']}

def prepare(frame, train_ix):
    f=frame.copy()
    f['weighted_fast']=f.fast*f.fit_fast
    slopes=f[['fast','medium','slow']]
    scales=slopes.loc[train_ix].abs().mean()
    f['blend']=(slopes/scales).mean(axis=1)
    return f.dropna()

def fit_checks(tr,te):
    records=[]
    for s in SPEEDS:
        a,b=tr['fit_'+s].quantile([.25,.75])
        for group,rows in [('all',te),('lower_quartile',te.loc[te['fit_'+s]<=a]),
                           ('upper_quartile',te.loc[te['fit_'+s]>=b])]:
            row=dict(slope=s,fit_group=group,lower_cut=a,upper_cut=b,n=len(rows),median_r2=rows['fit_'+s].median())
            for target in ['center','close_move']:
                g=rows[(rows[s].abs()>1e-7)&(rows[target].abs()>1e-7)]
                row[target+'_same_sign']=(np.sign(g[s])==np.sign(g[target])).mean()
                row[target+'_n']=len(g)
            records.append(row)
    pd.DataFrame(records).to_csv(OUT/'fit-groups.csv',index=False)

def folds(f,pilot):
    scores,bands,days,predictions=[],[],[],[]
    for fold,begin,end in pilot.FOLDS:
        ti=f.index<pd.Timestamp(begin,tz='UTC')
        frame=prepare(f,ti)
        train=frame.loc[frame.index<pd.Timestamp(begin,tz='UTC')]
        test=frame.loc[(frame.index>=pd.Timestamp(begin,tz='UTC'))&(frame.index<pd.Timestamp(end,tz='UTC'))]
        y=test[['low_move','high_move']].to_numpy()
        if fold=='final':
            fit_checks(train,test)
        train=train.rename(columns={'low_move':'low_bps','high_move':'high_bps'})
        for spec in SPECS:
            for method in ['linear','xgb','quantile']:
                p=pilot.estimate(method,train,test,'close',spec)
                meta=dict(fold=fold,features=spec,model=method)
                scores.append({**meta,**pilot.errors(y,p)})
                if fold!='final':
                    continue
                if spec in ('ATR14','both','fast_accel','fast_fit','blend','all'):
                    ae=pd.Series(np.abs(y-p).mean(axis=1),index=test.index)
                    days.extend([{**meta,'date':day,'mae':err} for day,err in ae.groupby(ae.index.date).mean().items()])
                if method=='quantile':
                    lo,hi=[pilot.estimate(method,train,test,'close',spec,q) for q in (.1,.9)]
                    bands.append({**meta,**pilot.band_metrics(y,lo,p,hi),**{'outer_'+k:v for k,v in pilot.errors(y,np.column_stack((lo[:,0],hi[:,1]))).items()}})
                if spec in ('both','all') and method=='quantile':
                    predictions.append(pd.DataFrame({'target_time':test.index,'features':spec,'low10':lo[:,0],'low50':p[:,0],'high50':p[:,1],'high90':hi[:,1]}))
    for filename,rows in [('scores',scores),('bands',bands),('daily',days)]:
        pd.DataFrame(rows).to_csv(OUT/(filename+'.csv'),index=False)
    pd.concat(predictions).to_csv(OUT/'quantiles.csv.gz',index=False)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    source=parser.parse_args().source.resolve()
    m=importlib.util.spec_from_file_location('pilot',source/'pilot.py')
    pilot=importlib.util.module_from_spec(m)
    m.loader.exec_module(pilot)
    pilot.SPECS=SPECS
    f=features(load(source))
    folds(f,pilot)
    correlations=[]
    for speed in SPEEDS:
        for lag in range(-20,2):
            # ret[t] is known at the forecast close; +1 evaluates the next return.
            aligned=pd.concat([f[speed],f.ret.shift(-lag)],axis=1).loc['2026-11-15':'2026-11-28'].copy()
            if lag==1:
                aligned.iloc[-1,1]=np.log1p(f.close_move.iloc[-1]/10000)*10000
            correlations.append(dict(speed=speed,return_offset=lag,n=aligned.dropna().shape[0],r=aligned.corr().iloc[0,1]))
    pd.DataFrame(correlations).to_csv(OUT/'lag-profile.csv',index=False)

if __name__=='__main__':
    main()
