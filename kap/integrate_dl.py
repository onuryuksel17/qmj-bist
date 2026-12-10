"""Kottan çıkan şirketler (DL) için: aylık fiyat/ME/getiri, çeyreklik korelasyon istatistikleri ve çeyreklik panel satırları.
Ayrıca hayatta kalanlar için 2009-2015 nakit akış tablosu tabanlı ak/cx/cu (İş Yatırım bilanço yaklaşımının yerine).
Çıktılar (ext/): dl_px_monthly.csv, dl_corrq.csv, dl_panel_q.csv, dl_meta.csv, kap_cf_survivors.csv, dl_events.csv"""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import sys, numpy as np, pandas as pd
sys.path.insert(0, QMJ_ROOT + 'kap')
from build_px import build_firm, monthly, corrq, xu100
from kap_panel import fixscale, firm_panel, usd_quarterly
E = QMJ_ROOT + 'ext/'

items = pd.read_parquet(QMJ_ROOT + 'kap/kap_items.parquet')
import os
if os.path.exists(QMJ_ROOT + 'kap/pdf_items.parquet'):           # kullanıcının KAP'tan elle indirdiği PDF tablolar
    items = pd.concat([items, pd.read_parquet(QMJ_ROOT + 'kap/pdf_items.parquet')], ignore_index=True)
items['codes'] = items.kod.astype(str).str.replace(',', '-').str.replace(' ', '').str.split('-')
L = pd.read_csv(QMJ_ROOT + 'kap_indirme_listesi.csv', encoding='utf-8-sig')
L = L[L.oncelik != '4-en son']
S = pd.read_csv(QMJ_ROOT + 'eksik_168_durum.csv', encoding='utf-8-sig'); S['kod'] = S.kod.str.strip()
D = pd.read_parquet(QMJ_ROOT + 'bulten/daily_equity.parquet', columns=['k', 't', 'close', 'volume'])
X = xu100()
usd = usd_quarterly()

# kanonik kod ve kod zinciri (tarih sırasıyla); çok sınıflı (ADANA A/B/C) için en çok işlem gören sınıf fiyat olarak alınır
meta = []
for r in L.itertuples():
    codes = r.kod.split('/')
    sub = D[D.k.isin(codes)]
    if r.kod == 'ADANA/ADBGR/ADNAC':
        main = sub.groupby('k').volume.sum().idxmax(); px = sub[sub.k == main]
    else:
        px = sub.sort_values('t').drop_duplicates('t', keep='last')
    canon = px.sort_values('t').k.iloc[-1] if len(px) else codes[-1]
    st = S[S.kod.isin(codes)]
    acik = ' '.join(st.aciklama.dropna().astype(str))
    meta.append(dict(k=canon, kodlar=r.kod, ilk=px.t.min(), son=px.t.max(),
                     kapanma=pd.to_datetime(st.kapanma_tarihi, errors='coerce').max(),
                     birlesme=('devir' in acik.lower()) or ('birleş' in acik.lower()) or ('acquired' in acik.lower()), px=px))
DLm = pd.DataFrame([{k: v for k, v in m.items() if k != 'px'} for m in meta])

MON, COR, PAN, LOG = [], [], [], []
for m in meta:
    codes = set(m['kodlar'].split('/'))
    it = items[items.codes.map(lambda c: bool(set(c) & codes))].copy()
    if it.empty or m['px'].empty:
        print('veri yok', m['kodlar']); continue
    it = fixscale(it)
    pan = firm_panel(it, usd); pan['k'] = m['k']; PAN.append(pan)
    px, log = build_firm(m['px'][['k', 't', 'close']].assign(k=m['k']), it[['y', 'qq', 'ps', 'c_div']], m['k'])
    LOG += log
    M = monthly(px, m['k'])
    # ekonomik pay endeksi (yalnız bedelsiz/bölünme), son ay = 1
    bon = px.ev.str.startswith('bedelsiz') | px.ev.str.startswith('azaltim')
    fac = pd.Series(1.0, index=px.index)
    for i in px.index[bon]:
        R = float(px.at[i, 'ev'].split('R=')[1]); fac[i] = R
    px['econ_c'] = fac.cumprod()
    e = px.groupby(px.t.dt.year * 100 + px.t.dt.month).econ_c.last()
    M['econ'] = M.ym.map(e) / e.iloc[-1]
    MON.append(M); COR.append(corrq(px, X, m['k']))

DLm.to_csv(E + 'dl_meta.csv', index=False)
pd.concat(MON).to_csv(E + 'dl_px_monthly.csv', index=False)
pd.concat(COR).to_csv(E + 'dl_corrq.csv', index=False)
P = pd.concat(PAN); P.to_csv(E + 'dl_panel_q.csv', index=False)
pd.DataFrame(LOG, columns=['k', 'tarih', 'R', 'g', 'olay']).to_csv(E + 'dl_events.csv', index=False)
print('DL şirket', DLm.shape[0], '| panel satır', len(P), '| aylık satır', sum(len(x) for x in MON), '| olay', len(LOG))

# hayatta kalanlar: 2009-2015 nakit akış tabanlı ak/cx/cu
U = set(pd.read_csv(QMJ_ROOT + 'bt_long/univ.csv').k)
sv = items[items.kaynak.str.startswith('kap_mt')].copy()
sv = sv[sv.codes.map(lambda c: len(c) == 1 and c[0] in U)]
sv['k1'] = sv.codes.str[0]
OUT = []
for k, it in sv.groupby('k1'):
    pan = firm_panel(fixscale(it), usd); pan['k'] = k; OUT.append(pan)
C = pd.concat(OUT)
C[['k', 'y', 'qq', 'q', 'ak', 'cx', 'cu', 'ak_bs', 'div', 'pb', 'sat', 'nk', 'ta', 'ps']].to_csv(E + 'kap_cf_survivors.csv', index=False)
print('hayatta kalan', C.k.nunique(), 'şirket,', len(C), 'çeyrek; ak bilanço yedeği oranı', round(C.ak_bs.mean(), 3))
