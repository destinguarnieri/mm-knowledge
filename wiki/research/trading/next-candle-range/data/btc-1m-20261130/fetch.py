from concurrent.futures import ThreadPoolExecutor
from datetime import date,timedelta
from pathlib import Path
from urllib.request import urlopen
from hashlib import sha256
from time import sleep
import json

ROOT=Path(__file__).resolve().parent
def get(url):
    for attempt in range(3):
        try:
            with urlopen(url,timeout=30) as response:
                return response.read()
        except OSError:
            if attempt==2:
                raise
            sleep(attempt+1)

def fetch(period):
    kind='monthly' if len(period)==7 else 'daily'
    filename=f'BTCUSDT-1m-{period}.zip'
    url=f'https://data.binance.vision/data/futures/um/{kind}/klines/BTCUSDT/1m/{filename}'
    data=get(url)
    expected=get(url+'.CHECKSUM').decode().split()[0]
    assert sha256(data).hexdigest()==expected, filename
    (ROOT/'archive'/filename).write_bytes(data)
    return dict(file=filename,url=url,sha256=expected)

if __name__=='__main__':
    (ROOT/'archive').mkdir(exist_ok=True)
    periods=['2026-09','2026-10']+[(date(2026,11,1)+timedelta(days=i)).isoformat() for i in range(28)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        files=list(pool.map(fetch,periods))
    (ROOT/'sources.json').write_text(json.dumps(files,indent=2)+'\n')
    print('Verified archives:',len(files))
