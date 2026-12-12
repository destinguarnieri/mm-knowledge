"""Emit chart data for the pre-existing BTC chart window with a 15-minute tail."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
from edges import PARTS, features,load,partition,groups
from replicate import eth_frame
from edge_probabilities import prepare, estimates


def chart_windows(btc):
    review=partition(btc,'review')
    cohort=groups(btc)
    origin=btc.index.get_loc(pd.Timestamp('2026-11-16 14:30',tz='UTC'))
    selection={'Original Nov 16 window':(origin,0,'large','lower')}
    for size,group in [('large','outer, large range'),('small','outer, small range')]:
        for side,sign in [('upper',1),('lower',-1)]:
            ids=np.flatnonzero(review & cohort[group] & (btc.call==sign))
            origin=int(ids[0])
            selection[f'First {size} {side} close']=(origin,8,size,side)
    windows={}
    test_ids=np.unique(np.concatenate([np.arange(i-offset,i-offset+45) for i,offset,_,_ in selection.values()]))
    tr=np.flatnonzero(partition(btc,'train'))
    cuts=np.unique(btc.atr14.iloc[tr].quantile([.1,.25,.5,.75,.9]).to_numpy())
    probabilities={edge:np.empty((len(test_ids),15)) for edge in ['high','low']}
    training_samples={}
    for lead in range(1,16):
        for edge in probabilities:
            train=prepare(btc,tr,lead,edge,cuts,.1)
            if lead in (4,10): training_samples[edge,lead]=train
            test=prepare(btc,test_ids,lead,edge,cuts,.1)
            probabilities[edge][:,lead-1]=estimates(train,test)['+ range regime']
    updates={}
    for edge in probabilities:
        for horizon,elapsed in [(5,1),(15,5)]:
            remaining=horizon-elapsed
            advanced=prepare(btc,test_ids+elapsed,remaining,edge,cuts,.1)
            latest=btc.close.to_numpy()[test_ids+elapsed]
            level=btc[edge].to_numpy()[test_ids]
            sign=1 if edge=='high' else -1
            unit=btc.atr14.to_numpy()[test_ids+elapsed]*latest/10000
            advanced['threshold']=(sign*(level-latest)-.05)/unit
            p_new=estimates(training_samples[edge,remaining],advanced)['+ range regime']
            p0=probabilities[edge][:,elapsed-1]
            p1=probabilities[edge][:,horizon-1]
            p_old=np.divide(p1-p0,1-p0,out=np.zeros_like(p0),where=p0<1-1e-10)
            reached=np.logical_or.reduce([sign*(btc[edge].to_numpy()[test_ids+k]-level)>=-1e-8 for k in range(1,elapsed+1)])
            assert np.all((p0<1-1e-10)|reached)
            updates[edge,elapsed]=[None if hit else [round(float(a),5),round(float(b),5)]
                                   for hit,a,b in zip(reached,p_old,p_new)]
    for key,(i,offset,size,side) in selection.items():
        start=i-offset
        d=btc.iloc[start:start+60].copy()
        d['time']=d.index.strftime('%H:%M')
        cols=['time','open','high','low','close','fill','body_fraction','ratio','location']
        rows=d[cols].round(8).to_dict('records')
        for j,r in enumerate(rows[:45]):
            pos=np.searchsorted(test_ids,start+j)
            for edge in probabilities:
                r['touch_'+edge]=probabilities[edge][pos].round(5).tolist()
                for elapsed in (1,5):
                    r['update_'+edge+str(elapsed)]=updates[edge,elapsed][pos]
        windows[key]=dict(bars=rows,origin=offset,size=size,side=side,date=d.index[offset].strftime('%d %b %Y'))
    return windows


def assemble(source,out):
    btc=features(load(source,out))
    eth=eth_frame(out)
    PARTS['eth']=('2026-11-15','2026-11-30')
    curves={}
    for sample in ['early','review','fresh','eth']:
        frame=eth if sample=='eth' else btc
        curves[sample]={}
        for size,group in [('large','outer, large range'),('small','outer, small range')]:
            base=partition(frame,sample)&groups(frame)[group]
            for side in ('upper','lower'):
                ids=np.flatnonzero(base & (frame.call==(1 if side=='upper' else -1)))
                assert len(ids)>0
                bodies=frame.body_fraction.to_numpy()[ids]
                for body,subset in [('all',ids),('full',ids[bodies>=.75]),('thin',ids[bodies<=.25])]:
                    curve={'n':len(subset)}
                    for col in ('high','low'):
                        a=frame[col].to_numpy()
                        curve[col]=[float(np.median((a[subset+k]-a[subset])/frame.close.to_numpy()[subset]*10000))
                                    for k in range(16)] if len(subset) else []
                    curves[sample][size+'_'+side+'_'+body]=curve
    return dict(windows=chart_windows(btc),curves=curves)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    args=p.parse_args();print(json.dumps(assemble(args.source,args.out),allow_nan=False,separators=(',',':')))
