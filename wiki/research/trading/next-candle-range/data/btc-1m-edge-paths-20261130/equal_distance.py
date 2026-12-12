"""Reach either of two fixed levels equidistant from the completed candle's close."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd
from edges import PARTS,features,groups,load,partition
from replicate import eth_frame


def tally(d,split):
    cases=groups(d)
    outer=cases['close outer 10%']
    cases.update({'large upper':cases['outer, large range']&(d.call>0),
                  'large lower':cases['outer, large range']&(d.call<0),
                  'outer, high fill':outer&(d['fill']>=.75),
                  'outer, low fill':outer&(d['fill']<=.25)})
    rows=[]
    for group in ['all','outer, large range','outer, small range','large upper','large lower',
                  'outer, full body','outer, thin body','outer, high fill','outer, low fill']:
        ids=np.flatnonzero(partition(d,split)&cases[group]&(d.call!=0))
        if len(ids)==0: continue
        close=d.close.to_numpy()[ids];pos=d.call.to_numpy()[ids]>0
        atr=close*d.atr14.to_numpy()[ids]/10000
        for h in (1,5,15):
            high=np.maximum.reduce([d.high.to_numpy()[ids+j] for j in range(1,h+1)])
            low=np.minimum.reduce([d.low.to_numpy()[ids+j] for j in range(1,h+1)])
            for mult in (.5,1):
                top=high>=close+mult*atr
                bot=low<=close-mult*atr
                frame=pd.DataFrame(dict(with_call=np.where(pos,top,bot),against_call=np.where(pos,bot,top),
                                        both=top&bot,neither=~(top|bot),n=1),index=d.index[ids])
                for day,g in frame.groupby(frame.index.date):
                    rows.append(dict(split=split,group=group,lead=h,atr_multiple=mult,date=str(day),**g.sum().to_dict()))
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path);parser.add_argument('out',type=Path);args=parser.parse_args()
    btc=features(load(args.source,args.out));eth=eth_frame(args.out)
    PARTS['eth']=('2026-11-15','2026-11-30')
    rows=[]
    for name in ('early','review','fresh','eth'):
        rows+=tally(eth if name=='eth' else btc,name)
    pd.DataFrame(rows).to_csv(args.out/'equal_distance_counts.csv',index=False)
