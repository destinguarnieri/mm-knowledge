from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import PercentFormatter

root=Path(__file__).resolve().parent
data=pd.read_csv(root/'regimes.csv')
a=data.query("period=='atr1'").reset_index(drop=True)
b=data.query("period=='atr14'").reset_index(drop=True)
assert list(a.n)==list(b.n) and a.n.sum()==20160
x=np.arange(len(a))
fig,ax=plt.subplots(figsize=(9.5,4.5),layout='constrained')
for offsets,frame,color,label in [(-.18,a,'#ae4b19','Close ± ATR(1)'),(.18,b,'#225e98','Close ± Wilder ATR(14)')]:
    bars=ax.bar(x+offsets,frame.coverage*100,width=.34,color=color,label=label)
    ax.bar_label(bars,fmt='%.1f%%',fontsize=10,padding=3)
ax.set_xticks(x,[f'{label}\n{n:,} forecasts' for label,n in zip(a.relative_current_true_range,a.n)])
ax.set(ylim=(0,101),ylabel='Whole next candles inside band',xlabel='Current true range as a multiple of Wilder ATR(14)')
ax.yaxis.set_major_formatter(PercentFormatter(100,decimals=0))
ax.set_title('BTC one-minute band coverage after small and large candles',loc='left',weight='bold',pad=24)
fig.text(.075,.918,'15–28 November 2026 UTC',fontsize=9,color='#465362')
ax.legend(ncol=2,loc='lower right',bbox_to_anchor=(1,1),frameon=False,fontsize=9)
ax.spines[['top','right']].set_visible(False)
ax.set_axisbelow(True)
ax.grid(axis='y',alpha=.18)
fig.savefig(root/'coverage-by-current-range.png',dpi=145)
