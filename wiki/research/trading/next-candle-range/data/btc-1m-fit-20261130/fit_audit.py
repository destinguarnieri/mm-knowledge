"""Compare repo slope and R² with directly centered OLS on each identical window."""
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view
from app.lib.indicators.momentum.slope import lr_slope
from app.lib.indicators.moving_averages.ema_padded import EMA_P
from app.lib.indicators.volatility.atr_padded import ATR_P

OUT=Path(__file__).resolve().parent
SPEEDS={'fast':(10,3),'slow':(200,3),'medium':(50,3),'raw3':(1,3),'raw':(1,20),'slow18':(200,18),'slow42':(200,42),'slow84':(200,84)}

def load(source):
    parts=[]
    for rec in json.loads((source/'sources.json').read_text()):
        archive=source/'archive'/rec['file']
        assert hashlib.sha256(archive.read_bytes()).hexdigest()==rec['sha256']
        parts.append(pd.read_csv(archive,usecols=['open_time','high','low','close']))
    bars=pd.concat(parts,ignore_index=True)
    assert len(bars)==128160 and bars.open_time.diff().iloc[1:].eq(60000).all()
    bars.index=pd.to_datetime(bars.pop('open_time'),unit='ms',utc=True)+pd.Timedelta(minutes=1)
    return bars

def centered(y,k):
    idx=np.arange(k)-(k-1)/2
    window=sliding_window_view(np.log(y),k)
    delta=window-window.mean(axis=1,keepdims=True)
    numerator=delta@idx
    var=idx@idx
    slope=numerator/var*10000
    denom=np.einsum('ij,ij->i',delta,delta)*var
    defined=np.ptp(window,axis=1)>0
    r2=np.divide(numerator**2,denom,out=np.zeros_like(slope),where=defined)
    return np.r_[np.full(k-1,np.nan),slope],np.r_[np.full(k-1,np.nan),r2]

def features(bars):
    c=bars.close.to_numpy()
    frame=pd.DataFrame(index=bars.index)
    for n in (1,14):
        frame[f'atr{n}']=ATR_P(bars.high.to_numpy(),bars.low.to_numpy(),c,n)/c*10000
    for key,px in [('low',bars.low),('high',bars.high),('close',bars.close)]:
        frame[key+'_move']=(px.shift(-1)-c)/c*10000
    frame['center']=(frame.low_move+frame.high_move)/2
    frame['ret']=np.log(bars.close).diff()*10000
    audits=[]
    mask=(frame.index>=pd.Timestamp('2026-11-15',tz='UTC')) & (frame.index<pd.Timestamp('2026-11-29',tz='UTC'))
    for name,(span,k) in SPEEDS.items():
        y=EMA_P(c,span)
        direct_s,direct_r= centered(y,k)
        lib=lr_slope(y,k)
        lib_s,lib_r=lib['slope']*10000,lib['r2']
        frame[name]=direct_s
        frame['fit_'+name]=direct_r
        if name=='slow':
            at=np.flatnonzero(mask)[np.argmax(lib_r[mask])]
            sample=y[at-k+1:at+1]
            reference=np.corrcoef(np.arange(k),np.log(sample))[0,1]**2
            np.testing.assert_allclose(direct_r[at],reference,rtol=1e-8)
            evidence=dict(target_open=str(frame.index[at]),ema200_prices=sample.tolist(),
                          full_library=lib_r[at],last_window_library=lr_slope(sample,k)['r2'][-1],
                          centered=direct_r[at],pearson_squared=reference)
            (OUT/'worst-window.json').write_text(json.dumps(evidence,indent=2))
        se=(lib_s-direct_s)[mask]; re=(lib_r-direct_r)[mask]
        audits.append(dict(speed=name,n=len(re),r2_over_1_001=(lib_r[mask]>1.001).sum(),r2_over_1_01=(lib_r[mask]>1.01).sum(),
                       r2_abs_error_over_05=(np.abs(re)>.05).sum(),r2_error_med=np.median(np.abs(re)),
                       r2_error_p99=np.quantile(np.abs(re),.99),r2_error_max=np.max(np.abs(re)),library_r2_max=lib_r[mask].max(),
                       slope_mae=np.abs(se).mean(),slope_error_p99=np.quantile(np.abs(se),.99),slope_error_max=np.max(np.abs(se)),
                       reference_r2_med=np.median(direct_r[mask])))
    pd.DataFrame(audits).to_csv(OUT/'fit-audit.csv',index=False)
    frame['accel']=frame.fast.diff()
    # OLS coefficient through three consecutive signed slopes, in BPS/bar².
    frame['accel3']=frame.fast.diff(2)/2
    return frame.loc['2026-09-02':'2026-11-28'].copy()
