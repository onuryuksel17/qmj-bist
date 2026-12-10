"""KAP eski şablon (MT_KOD.xls, 2009Q1-2016Q1) -> uzun tablo.
Her dosya: başlık satırı 'ÜNVAN / KOD , YYYY/N Aylık|Yıllık [] GG.AA.YYYY SS:DD:SS' (yayın zamanı),
bölümler (bilanço, gelir, nakit akış, özkaynak), her bölümde 'Cari Dönem' / 'Önceki Dönem' sütunları.
Çıktı satırı: kod, donem_etiket, yayin, dosya, bolum, sira, kalem, cari, onceki, tur (konsolide/solo)."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import glob, io, json, os, re, sys, zipfile, warnings
from multiprocessing import Pool
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
S = _os.environ.get('KAP_RAW', QMJ_ROOT + 'raw/kap/')
OUT = os.environ.get('OUT', QMJ_ROOT + 'kap/mt_long.parquet')

SEC = [('bil', re.compile(r'^(Bilanço|Finansal Durum Tablosu)', re.I)),
       ('gel', re.compile(r'^(Gelir Tablosu|Kar veya Zarar Tablosu|Kar veya Zarar ve Diğer)', re.I)),
       ('kap', re.compile(r'^(Kapsamlı Gelir Tablosu|Diğer Kapsamlı Gelir Tablosu)', re.I)),
       ('nak', re.compile(r'^Nakit Ak', re.I)),
       ('ozk', re.compile(r'^(Özsermaye|Özkaynak) Değişim', re.I)),
       ('dip', re.compile(r'^Finansal Tablo Dipnot', re.I))]
HDR = re.compile(r'^(.*?)/\s*([A-Z0-9\-]+)\s*,\s*(\d{4})/(\d+ Aylık|Yıllık)\s*\[.*?\]\s*([\d\.]+)?\s*([\d:]+)?')

def num(x):
    if x is None: return np.nan
    if isinstance(x, (int, float)): return float(x)
    s = str(x).strip().replace(' ', '')
    if s in ('', '-', 'nan'): return np.nan
    s2 = s.replace('.', '').replace(',', '.') if re.fullmatch(r'-?[\d\.]+,\d+', s) else s
    try: return float(s2)
    except ValueError: return np.nan

def parse_bytes(b, fname):
    v = pd.read_excel(io.BytesIO(b), header=None, dtype=object)
    lab = v[0].map(lambda x: str(x).strip() if pd.notna(x) else '')
    h = HDR.match(lab.iloc[0]) if len(lab) else None
    meta = dict(unvan=h.group(1).strip() if h else '', kod=h.group(2) if h else os.path.basename(fname)[3:-4],
                yil=int(h.group(3)) if h else None, donem=h.group(4) if h else None,
                yayin=(h.group(5) or '') + ' ' + (h.group(6) or '') if h else '')
    rows = []; sec = None; ccur = cprev = None; tur = None; seen = set(); mult = 1.0
    for i in range(1, len(v)):
        l = lab.iloc[i]
        for nm, rx in SEC:
            if rx.match(l) and all(pd.isna(x) or str(x).strip() == '' for x in v.iloc[i, 1:4]):
                sec = nm; ccur = cprev = None; break
        if sec in (None, 'ozk', 'dip'): continue
        cells = [str(x).strip() if pd.notna(x) else '' for x in v.iloc[i].tolist()]
        if 'Cari Dönem' in cells:
            ccur = cells.index('Cari Dönem'); cprev = cells.index('Önceki Dönem') if 'Önceki Dönem' in cells else None
            continue
        if l == 'Finansal Tablo Türü' and ccur is not None:
            tur = tur or cells[ccur]; continue
        if l == 'Raporlama Birimi' and ccur is not None:
            u = cells[ccur].upper()
            mult = 1e6 if 'MİLYON' in u or 'MILYON' in u else (1e3 if 'BİN' in u or 'BIN' in u else (1.0 if 'TL' in u or u == '' else np.nan))
            continue
        if l in ('Dönem', '') or ccur is None: continue
        cur = num(v.iat[i, ccur]) * mult; prv = (num(v.iat[i, cprev]) if cprev is not None else np.nan) * mult
        key = (sec, l)
        if np.isnan(cur) and np.isnan(prv):
            if key not in seen: rows.append((sec, i, l, cur, prv)); seen.add(key)
            continue
        rows.append((sec, i, l, cur, prv)); seen.add(key)
    d = pd.DataFrame(rows, columns=['bolum', 'sira', 'kalem', 'cari', 'onceki'])
    # aynı bölümde aynı kalem birden çok kez (boş şablon blokları): dolu olanı tut
    d['dolu'] = d[['cari', 'onceki']].notna().any(axis=1)
    filled = set(zip(d.bolum[d.dolu], d.kalem[d.dolu]))
    d = d[d.dolu | ~pd.Series([(b, k) in filled for b, k in zip(d.bolum, d.kalem)], index=d.index)]
    d = d.drop_duplicates(['bolum', 'kalem', 'cari', 'onceki']).sort_values(['bolum', 'sira']).drop(columns='dolu')
    for k, x in meta.items(): d[k] = x
    d['tur'] = tur; d['dosya'] = fname
    return d

def job(arg):
    src, member = arg
    try:
        if src.endswith('.zip'):
            b = zipfile.ZipFile(src).read(member)
        else:
            b = open(member, 'rb').read()
        d = parse_bytes(b, os.path.basename(src) + '::' + os.path.basename(member))
        return d, None
    except Exception as e:
        return None, (src, member, repr(e)[:200])

if __name__ == '__main__':
    tasks = []
    for f in sorted(glob.glob(S + '*.zip')):
        try: z = zipfile.ZipFile(f)
        except zipfile.BadZipFile: continue
        ms = [m for m in z.namelist() if os.path.basename(m).startswith('MT_') and m.endswith('.xls')]
        tasks += [(f, m) for m in ms]
    tasks += [('rar21', p) for p in sorted(glob.glob(QMJ_ROOT + 'kap/rar21/MT_*.xls'))]
    if len(sys.argv) > 1: tasks = tasks[:int(sys.argv[1])]
    print('dosya', len(tasks), flush=True)
    out, bad = [], []
    with Pool(4) as p:
        for i, (d, e) in enumerate(p.imap_unordered(job, tasks, chunksize=20)):
            if d is not None: out.append(d)
            else: bad.append(e)
            if i % 1000 == 0: print(i, flush=True)
    D = pd.concat(out, ignore_index=True)
    D.to_parquet(OUT, index=False)
    print(D.shape, 'hata', len(bad)); print(bad[:5])
