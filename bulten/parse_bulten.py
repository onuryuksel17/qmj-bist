"""thb zip'lerini tek uzun tabloya çevirir: k, t, prev, open, low, high, close, vwap, value, volume, ca (ortaklık işlemi bayrağı, yalnız csv dönemi).
xls (2008-~2016): her sayfada 'KAPANI' içeren başlık satırı aranır, sütunlar başlık adına göre eşlenir.
csv (sonrası): ';' ayraçlı, ilk satır Türkçe başlık, ikinci satır İngilizce başlık."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import glob, io, os, re, sys, zipfile, warnings
import numpy as np, pandas as pd
warnings.filterwarnings('ignore')
Z = QMJ_ROOT + 'bulten/zip/'
OUT = QMJ_ROOT + 'bulten/daily_all.parquet'
CODE = re.compile(r'^[A-Z0-9]{3,6}\.[A-Z]{1,2}$')

def norm(h):
    h = str(h).upper().replace('\n', ' ')
    for a, b in zip('İŞĞÜÖÇı', 'ISGUOCI'): h = h.replace(a, b)
    return re.sub(r'\s+', ' ', h).strip()

def map_cols(hdr):
    m = {}
    for j, h in enumerate(hdr):
        h = norm(h)
        if 'KODU' in h and 'k' not in m: m['k'] = j
        elif 'ONCEKI KAPANIS' in h: m['prev'] = j
        elif h.startswith('ACILIS FIYATI'): m['open'] = j
        elif h.startswith('EN DUSUK'): m['low'] = j
        elif h.startswith('EN YUKSEK'): m['high'] = j
        elif h.startswith('KAPANIS FIYATI') and 'close' not in m: m['close'] = j
        elif h.startswith('AGIRLIKLI ORTALAMA') and 'vwap' not in m: m['vwap'] = j
        elif h.startswith('TOPLAM ISLEM HACMI'): m['value'] = j
        elif h.startswith('TOPLAM ISLEM ADEDI') or h.startswith('TOPLAM ISLEM MIKTARI'): m['volume'] = j
    return m

def parse_xls(b, t):
    out = []
    for sh, v in pd.read_excel(io.BytesIO(b), sheet_name=None, header=None).items():
        if sh.strip().upper().startswith('BDTSP'): continue      # borsa dışı toptan satış, fiyat değil
        s = v.astype(str)
        hr = s.apply(lambda c: c.str.contains('KAPANI', na=False)).any(axis=1)
        if not hr.any(): continue
        m = map_cols(v.loc[hr.idxmax()].tolist())
        if 'k' not in m or 'close' not in m: continue
        r = v[s[m['k']].str.strip().str.match(CODE)]
        if r.empty: continue
        d = pd.DataFrame({c: r[j].values for c, j in m.items()})
        d['sheet'] = sh; out.append(d)
    return pd.concat(out) if out else pd.DataFrame()

def parse_csv(b, t):
    txt = b.decode('utf-8', errors='replace') if b[:3] != b'\xef\xbb\xbf' else b[3:].decode('utf-8')
    lines = txt.splitlines()
    d = pd.read_csv(io.StringIO('\n'.join([lines[0]] + lines[2:])), sep=';', dtype=str)
    d.columns = [norm(c) for c in d.columns]
    g = lambda c: d[c] if c in d else np.nan
    o = pd.DataFrame({'k': d['ISLEM KODU'], 'prev': g('ONCEKI KAPANIS FIYATI'), 'open': g('ACILIS FIYATI'),
                      'low': g('EN DUSUK FIYAT'), 'high': g('EN YUKSEK FIYAT'), 'close': g('KAPANIS FIYATI'),
                      'vwap': g('A.O.F'), 'value': g('TOPLAM ISLEM HACMI'), 'volume': g('TOPLAM ISLEM ADEDI'),
                      'ca': g('OZSERMAYE HALI'), 'ref': g('REFERANS FIYAT'), 'b100': g('BIST 100 ENDEKS'),
                      'mkt': g('PAZAR')})
    return o

def parse_zip(f):
    t = pd.Timestamp(os.path.basename(f)[3:11])
    z = zipfile.ZipFile(f); n = z.namelist()[0]; b = z.read(n)
    d = parse_csv(b, t) if n.lower().endswith('.csv') else parse_xls(b, t)
    if d.empty: return d
    d['k'] = d.k.astype(str).str.strip(); d['t'] = t
    for c in ['prev', 'open', 'low', 'high', 'close', 'vwap', 'value', 'volume', 'ref']:
        if c in d: d[c] = pd.to_numeric(d[c].astype(str).str.replace(',', '.'), errors='coerce')
    return d

if __name__ == '__main__':
    files = sorted(glob.glob(Z + '*.zip'))
    if len(sys.argv) > 1: files = files[:int(sys.argv[1])]
    parts, bad = [], []
    for i, f in enumerate(files):
        try: parts.append(parse_zip(f))
        except Exception as e: bad.append((f, repr(e)))
        if i % 250 == 0: print(i, len(files), flush=True)
    D = pd.concat(parts, ignore_index=True)
    D = D.drop_duplicates(['k', 't'])
    D.to_parquet(OUT, index=False)
    print(D.shape, D.k.nunique(), D.t.min(), D.t.max(), 'bad', len(bad)); print(bad[:5])
