"""Borsa İstanbul günlük pay piyasası bülteni arşivi (thb) - nazik, tek kanallı indirici.
Her işgünü için önce 2. seans (gün sonu, 2008-2015), yoksa 1 (tek seans dönemi) denenir.
Dosyalar zip olarak saklanır; 404 olan günler (tatil) miss.txt'ye yazılır, tekrar sorulmaz."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import os, random, sys, time, urllib.request, urllib.error
import pandas as pd
D = QMJ_ROOT + 'bulten/zip/'; os.makedirs(D, exist_ok=True)
MISS = QMJ_ROOT + 'bulten/miss.txt'
miss = set(open(MISS).read().split()) if os.path.exists(MISS) else set()
start, end = sys.argv[1], sys.argv[2]
days = pd.bdate_range(start, end)
log = open(QMJ_ROOT + 'bulten/log.txt', 'a')
U = 'https://www.borsaistanbul.com/data/thb/{y}/{m}/thb{y}{m}{d}{s}.zip'

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (research; low rate)'})
    for a in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                return b if b[:2] == b'PK' else None
        except urllib.error.HTTPError as e:
            if e.code == 404: return None
            w = 120*(a+1) if e.code in (429, 503) else 30*(a+1)
            print(time.strftime('%H:%M:%S'), url, 'HTTP', e.code, 'sleep', w, file=log, flush=True); time.sleep(w)
        except Exception as e:
            print(time.strftime('%H:%M:%S'), url, 'ERR', e, file=log, flush=True); time.sleep(30*(a+1))
    return 'FAIL'

n = 0
for i, t in enumerate(days):
    key = t.strftime('%Y%m%d')
    if key in miss or any(os.path.exists(f'{D}thb{key}{s}.zip') for s in (1, 2)): continue
    got = False
    for s in ((2, 1) if t.year <= 2016 else (1, 2)):
        b = get(U.format(y=t.strftime('%Y'), m=t.strftime('%m'), d=t.strftime('%d'), s=s))
        time.sleep(random.uniform(1.2, 2.0)); n += 1
        if b == 'FAIL': got = None; break
        if b:
            open(f'{D}thb{key}{s}.zip', 'wb').write(b); got = True; break
    if got is False:
        miss.add(key); open(MISS, 'a').write(key + '\n')
    if i % 20 == 0:
        print(time.strftime('%H:%M:%S'), f'{key} | {i+1}/{len(days)} gün (%{100*(i+1)/len(days):.1f}) | istek {n}', file=log, flush=True)
print('DONE', n, file=log, flush=True)
