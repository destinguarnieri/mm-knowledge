"""Forward versus trailing return alignment and how straight each slope window was."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd

root=Path(__file__).resolve().parent
lag=pd.read_csv(root/'lag-profile.csv')
fit=pd.read_csv(root/'fit-groups.csv').query("fit_group=='all'").set_index('slope')
fig,(ax,bx)=plt.subplots(1,2,figsize=(10.8,4.1),layout='constrained',width_ratios=[1.65,1])
for speed,label,color,ls in [('fast','EMA10 · 3 closes','#a34c16','-'),('slow','EMA200 · 3 closes','#235b97','--'),('raw','Price · 20 closes','#167761','-.')]:
    d=lag.query('speed==@speed').set_index('return_offset')
    ax.plot(d.index,d.r,label=label,color=color,ls=ls,lw=1.9)
    ax.scatter(1,d.loc[1,'r'],color=color,s=25)
    bx.barh(label,fit.loc[speed,'median_r2'],color=color,height=.47)
    bx.text(fit.loc[speed,'median_r2']-.02,label,f"{fit.loc[speed,'median_r2']:.3f}",va='center',ha='right',color='white',fontweight='bold')
ax.axvline(0,lw=.9,color='#5d646c',ls=':')
ax.axhline(0,lw=.7,color='#657079')
ax.set(xticks=[-20,-15,-10,-5,0,1],xlabel='Return offset (0 = current bar, +1 = next)',ylabel='Correlation',title='Slope alignment with one-minute log returns')
ax.legend(frameon=False,loc='upper left',fontsize=9)
bx.set(xlim=(0,1.05),xlabel='Median trailing R²',title='Fit to the input series')
bx.invert_yaxis()
for a in (ax,bx):
    a.spines[['top','right']].set_visible(False)
fig.suptitle('BTCUSDT perpetual · 15–28 November 2026 UTC',fontsize=14,fontweight='bold')
fig.savefig(root/'lag-and-fit.png',dpi=145)
