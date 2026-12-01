"""Replay offline into a new directory using the mm_v04 backend environment."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path,help='New directory for results and copied input archives')
    parser.add_argument('--source',type=Path,help='Original dated BTC archive bundle')
    args=parser.parse_args()
    bundle=Path(__file__).resolve().parent
    dest=args.destination.resolve()
    dest.mkdir(parents=True,exist_ok=False)
    source=(args.source or bundle.parent/'btc-1m-20261130').resolve()
    shutil.copyfile(bundle/'BTCUSDT-1m-2026-11-29.zip',dest/'BTCUSDT-1m-2026-11-29.zip')
    shutil.copytree(bundle/'eth',dest/'eth')
    env={**os.environ,'OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'}
    for script,flags in [
        ('edges',['--fresh','--models']),('bands',['--fresh']),('body_match',['--fresh']),
        ('follow_edges',['--fresh']),('replicate',[]),('trajectory',[]),
        ('edge_probabilities',[]),('update_levels',[]),('equal_distance',[]),('checks',[])
    ]:
        subprocess.run([sys.executable,str(bundle/(script+'.py')),str(source),str(dest),*flags],env=env,check=True)
    output=subprocess.check_output([sys.executable,str(bundle/'chart_data.py'),str(source),str(dest)],env=env,text=True)
    data=json.loads(output)
    filename='btc-candle-body-range-ratio.html'
    template=(bundle/filename).read_text()
    prefix='  const {windows,curves}='
    lines=template.splitlines(keepends=True)
    slot=[i for i,line in enumerate(lines) if line.startswith(prefix)]
    assert len(slot)==1
    lines[slot[0]]=prefix+json.dumps(data,separators=(',',':'),allow_nan=False)+';\n'
    (dest/filename).write_text(''.join(lines))


if __name__=='__main__':
    main()
