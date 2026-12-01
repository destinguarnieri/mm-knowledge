"""BTCUSDT 1m endpoint pilot. Run fetch.py, then this script in the same folder."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sklearn.linear_model import LinearRegression
from xgboost import XGBRegressor

ROOT = Path(__file__).resolve().parent
SLOPES = ('ema10', 'ema200', 'log20')
SPECS = {'range': ['width'], 'range+return': ['width', 'ret']}
for slope in SLOPES:
    SPECS[slope] = ['width', slope]
    SPECS[slope+'+return'] = ['width', slope, 'ret']
FOLDS = [('val1','2026-11-01','2026-11-08'), ('val2','2026-11-08','2026-11-15'),
         ('final','2026-11-15','2026-11-29')]
TARGETS = ['low_bps','high_bps']


def load_frame():
    chunks = []
    for item in json.loads((ROOT/'sources.json').read_text()):
        path = ROOT/'archive'/item['file']
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item['sha256']
        chunks.append(pd.read_csv(path))
    bars = pd.concat(chunks, ignore_index=True)
    assert len(bars)==89*1440 and bars.open_time.diff().iloc[1:].eq(60000).all()
    assert bars.close_time.eq(bars.open_time+59999).all()
    prices = bars[['open','high','low','close']]
    assert np.isfinite(prices).all().all() and prices.gt(0).all().all()
    assert bars.high.eq(prices.max(axis=1)).all() and bars.low.eq(prices.min(axis=1)).all()
    close = bars.close
    width = (bars.high-bars.low)/bars.open*1e4
    target_time = pd.to_datetime(bars.open_time.shift(-1),unit='ms',utc=True)
    f = pd.DataFrame(dict(target_time=target_time,close=close, width=width.rolling(20).mean(),
                          mid=((bars.high+bars.low)/2-close)/close*1e4,ret=np.log(close).diff()*1e4,
                          low_bps=(bars.low.shift(-1)-close)/close*1e4,
                          high_bps=(bars.high.shift(-1)-close)/close*1e4))
    for span in (10,200):
        ema = close.ewm(span=span,adjust=False).mean()
        f[f'ema{span}'] = np.log(ema).diff(2)*5000
    # Centered-index OLS coefficient through all twenty log closes.
    x = np.arange(20)-9.5
    f['log20'] = pd.Series(np.correlate(np.log(close),x,mode='valid')*1e4/(x@x),index=bars.index[19:])
    for name in prices.columns:
        f['next_'+name] = bars[name].shift(-1)
    return f.set_index('target_time').iloc[:-1].loc['2026-09-02':].copy()


def lin_quantile(x, y, xt, q):
    # Smoothed pinball loss with a 0.001 BPS transition around zero residual.
    mean, scale = x.mean(axis=0),x.std(axis=0)
    design = np.column_stack((np.ones(len(x)),(x-mean)/scale))
    design_t = np.column_stack((np.ones(len(xt)),(xt-mean)/scale))
    def loss(beta):
        residual = y - design @ beta
        norm = np.hypot(residual,0.001)
        value = (q-0.5)*residual + 0.5*norm
        grad = -(design.T @ ((q-0.5) + 0.5*residual/norm))/len(y)
        return value.mean(),grad
    start = np.zeros(design.shape[1])
    start[0] = np.quantile(y,q)
    fit = minimize(loss,start,jac=True,method='L-BFGS-B',options={'ftol':1e-13,'gtol':1e-7,'maxiter':250})
    if not fit.success:
        raise ArithmeticError(fit.message)
    return design_t @ fit.x


def estimate(method, train, test, anchor, spec, quantile=0.5):
    cols = SPECS[spec]
    x, xt = train[cols].to_numpy(),test[cols].to_numpy()
    origin = train.mid.to_numpy()[:,None] if anchor=='mid' else 0.
    offset = test.mid.to_numpy()[:,None] if anchor=='mid' else 0.
    y = train[TARGETS].to_numpy()-origin
    if method=='quantile':
        pred=np.column_stack([lin_quantile(x,y[:,j],xt,quantile) for j in (0,1)])
    elif method=='linear':
        pred=LinearRegression().fit(x,y).predict(xt)
    elif method=='xgb':
        model=XGBRegressor(objective='reg:squarederror',tree_method='hist',n_estimators=100,max_depth=3,
                           learning_rate=0.05,min_child_weight=80,reg_lambda=1,n_jobs=2,random_state=17)
        pred=model.fit(x,y).predict(xt)
    else:
        raise ValueError(method)
    return pred+offset


def fixed(test, anchor, slope):
    shift = test.mid.to_numpy() if anchor=='mid' else np.zeros(len(test))
    if slope!='zero':
        shift=shift+test[slope].to_numpy()
    halfwidth=test.width.to_numpy()/2
    return np.column_stack([shift-halfwidth,shift+halfwidth])


def errors(y, p):
    delta = p-y
    absolute=np.abs(delta)
    return dict(n=len(y),low_mae=absolute[:,0].mean(),high_mae=absolute[:,1].mean(),
                endpoint_mae=absolute.mean(),center_mae=np.abs(delta.mean(axis=1)).mean(),
                width_mae=np.abs(delta[:,1]-delta[:,0]).mean(),low_bias=delta[:,0].mean(),
                high_bias=delta[:,1].mean(),inverted=int((p[:,0]>p[:,1]).sum()))


def band_metrics(y, lower, median, upper):
    out=dict(containment=((y[:,0]>=lower[:,0]) & (y[:,1]<=upper[:,1])).mean(),
             envelope_width=(upper[:,1]-lower[:,0]).mean())
    for j,label in enumerate(('low','high')):
        out[label+'_coverage']=((y[:,j]>=lower[:,j]) & (y[:,j]<=upper[:,j])).mean()
        out[label+'_band_width']=(upper[:,j]-lower[:,j]).mean()
        out[label+'_crossings']=int(((lower[:,j]>median[:,j])|(median[:,j]>upper[:,j])).sum())
        for q,p in ((0.1,lower),(0.5,median),(0.9,upper)):
            diff=y[:,j]-p[:,j]
            out[f'{label}_pinball{q}']=np.maximum(q*diff,(q-1)*diff).mean()
    return out


def evaluate_fold(frame, fold, begin, end, records, bands, selected):
    train=frame[frame.index<pd.Timestamp(begin,tz='UTC')]
    test=frame[(frame.index>=pd.Timestamp(begin,tz='UTC')) & (frame.index<pd.Timestamp(end,tz='UTC'))]
    assert train.index[-1]+pd.Timedelta(minutes=1)==test.index[0] and test.notna().all().all()
    y=test[TARGETS].to_numpy()
    saved=test.copy()
    for anchor in ('close','mid'):
        for spec in ('zero',*SLOPES):
            p=fixed(test,anchor,spec)
            records.append(dict(fold=fold,anchor=anchor,model='fixed',spec=spec,**errors(y,p)))
            if fold=='final':
                saved[[f'{anchor}_fixed_{spec}_{s}' for s in ('lo','hi')]]=p
        for method in ('linear','xgb','quantile'):
            for spec in SPECS:
                p=estimate(method,train,test,anchor,spec)
                records.append(dict(fold=fold,anchor=anchor,model=method,spec=spec,**errors(y,p)))
                if fold=='final' and (spec==selected[anchor,method] or spec=='range'):
                    key=f'{anchor}_{method}_{spec}'
                    saved[[key+'_'+s for s in ('lo','hi')]]=p
                    if method=='quantile':
                        low,high=[estimate(method,train,test,anchor,spec,q) for q in (0.1,0.9)]
                        bands.append(dict(anchor=anchor,spec=spec,**band_metrics(y,low,p,high)))
                        saved[[key+'_'+s for s in ('q10lo','q10hi')]]=low
                        saved[[key+'_'+s for s in ('q90lo','q90hi')]]=high
    if fold=='final':
        train_q=np.quantile(train[TARGETS],(0.1,0.5,0.9),axis=0)
        qarrays=[np.broadcast_to(q,y.shape) for q in train_q]
        bands.append(dict(anchor='close',spec='unconditional',**band_metrics(y,*qarrays)))
        saved.to_csv(ROOT/'holdout.csv.gz',float_format='%.10g',compression={'method':'gzip','mtime':0})
    print(fold,'train',len(train),'test',len(test),flush=True)


def main():
    frame=load_frame()
    rec,bands,selected=[],[],{}
    for fold,begin,end in FOLDS:
        if fold=='final':
            val=pd.DataFrame(rec).query("model != 'fixed'").groupby(['anchor','model','spec']).endpoint_mae.mean()
            selected={k:g.droplevel([0,1]).idxmin() for k,g in val.groupby(level=[0,1])}
            pd.DataFrame([dict(anchor=k[0],model=k[1],spec=v) for k,v in selected.items()]).to_csv(ROOT/'selection.csv',index=False)
        evaluate_fold(frame,fold,begin,end,rec,bands,selected)
    pd.DataFrame(rec).to_csv(ROOT/'scores.csv',index=False)
    pd.DataFrame(bands).to_csv(ROOT/'bands.csv',index=False)


if __name__=='__main__':
    main()
