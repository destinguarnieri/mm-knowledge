"""Fetch the fixed ETH replication window from Binance's public USD-M kline archive."""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

OUT=Path(__file__).resolve().parent/'eth'
BASE='https://data.binance.vision/data/futures/um/daily/klines/ETHUSDT/1m/'
def fetch(day):
    name=f'ETHUSDT-1m-2026-11-{day:02}.zip'
    url=BASE+name
    with urlopen(url+'.CHECKSUM',timeout=15) as r:
        checksum=r.read().decode().split()[0]
    with urlopen(url,timeout=20) as r:
        raw=r.read()
    assert hashlib.sha256(raw).hexdigest()==checksum
    (OUT/name).write_bytes(raw)
    return dict(file=name,url=url,sha256=checksum)

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        files=list(pool.map(fetch,range(14,30)))
    (OUT/'sources.json').write_text(json.dumps(files,indent=2)+'\n')
    print('Verified',len(files),'daily ETH archives')
