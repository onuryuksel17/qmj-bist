"""KAP yeni şablon (KOD_bildirimid_YYYY_Q.xls; aslında HTML, 2016Q2-2022Q4) -> uzun tablo.
Veri satırları: ['', kalem, dipnot, cari, önceki, (cari 3 aylık, önceki 3 aylık)].
Bölüm başlıkları: ['', 'Finansal Durum Tablosu (Bilanço)' | 'Kar veya Zarar Tablosu' | 'Diğer Kapsamlı Gelir Tablosu' | 'Nakit Akış Tablosu (...)' ].
Birim: 'Sunum Para Birimi' satırı (TL / 1.000 TL / ...). Değerler TL'ye çevrilir."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import glob, os, re, sys, zipfile
from multiprocessing import Pool
import numpy as np, pandas as pd
import lxml.html as LH
S = _os.environ.get('KAP_RAW', QMJ_ROOT + 'raw/kap/')
OUT = os.environ.get('OUT', QMJ_ROOT + 'kap/new_long.parquet')
SEC = [('bil', re.compile(r'^Finansal Durum Tablosu')), ('gel', re.compile(r'^Kar veya Zarar')),
       ('kap', re.compile(r'^Diğer Kapsamlı Gelir')), ('nak', re.compile(r'^Nakit Akış Tablosu')),
       ('ozk', re.compile(r'^Özkaynaklar Değişim'))]
FN = re.compile(r'^(.+?)_(\d+)_(\d{4})_(\d)\.xls$')

def num(s):
    s = s.strip().replace(' ', '')
    if s in ('', '-'): return np.nan
    neg = s.startswith('(') and s.endswith(')')
    s = s.strip('()').replace('.', '').replace(',', '.')
    try: v = float(s)
    except ValueError: return np.nan
    return -v if neg else v

def parse(b, name):
    m = FN.match(name)
    doc = LH.fromstring(b)
    sec = None; mult = 1.0; tur = None; rows = []; per = {}
    for i, tr in enumerate(doc.xpath('//tr')):
        c = [re.sub(r'\s+', ' ', x.text_content()).strip() for x in tr.xpath('./td|./th')]
        if not c: continue
        if c[0] == 'Sunum Para Birimi' and len(c) > 1:
            u = c[1].upper()
            mult = 1e3 if '1.000' in u and '1.000.000' not in u else (1e6 if '1.000.000' in u else 1.0)
            if 'TL' not in u and 'TRY' not in u: mult = np.nan            # döviz raporu: işaretle
            continue
        if c[0] == 'Finansal Tablo Niteliği' and len(c) > 1: tur = c[1]; continue
        if len(c) == 2 and c[0] == '':
            for nm, rx in SEC:
                if rx.match(c[1]): sec = nm; break
            continue
        if sec in (None, 'ozk', 'kap'): continue
        if len(c) >= 5 and c[0] == '' and any(x.startswith('Cari Dönem') for x in c[1:]):
            continue
        if len(c) >= 5 and c[0] == '' and c[1]:
            vals = [num(x) for x in c[3:7]]
            if all(np.isnan(v) for v in vals): continue
            vals += [np.nan] * (4 - len(vals))
            rows.append((sec, i, c[1], c[2], *vals))
    d = pd.DataFrame(rows, columns=['bolum', 'sira', 'kalem', 'dipnot', 'cari', 'onceki', 'cari3', 'onceki3'])
    for col in ['cari', 'onceki', 'cari3', 'onceki3']: d[col] = d[col] * mult
    d['kodlar'] = m.group(1); d['bildirim'] = int(m.group(2)); d['yil'] = int(m.group(3)); d['ceyrek'] = int(m.group(4))
    d['tur'] = tur; d['birim'] = mult
    return d

def job(arg):
    src, member = arg
    try:
        return parse(zipfile.ZipFile(src).read(member), os.path.basename(member)), None
    except Exception as e:
        return None, (src, member, repr(e)[:200])

if __name__ == '__main__':
    tasks = []
    for f in sorted(glob.glob(S + '*.zip')):
        try: z = zipfile.ZipFile(f)
        except zipfile.BadZipFile: continue
        tasks += [(f, m) for m in z.namelist() if FN.match(os.path.basename(m))]
    if len(sys.argv) > 1: tasks = tasks[:int(sys.argv[1])]
    print('dosya', len(tasks), flush=True)
    out, bad = [], []
    with Pool(2) as p:
        for i, (d, e) in enumerate(p.imap_unordered(job, tasks, chunksize=10)):
            if d is not None: out.append(d)
            else: bad.append(e)
            if i % 500 == 0: print(i, flush=True)
    D = pd.concat(out, ignore_index=True)
    D.to_parquet(OUT, index=False)
    print(D.shape, 'hata', len(bad)); print(bad[:5])
