"""Panel birleştirme (v2):
- 2016Q1+: Fintables (hayatta kalanlar); 2016 boşlukları İş Yatırım ile doldurulur.
- 2008-2015: İş Yatırım; ak/cx/cu ve yayın tarihi (pb) KAP orijinal tablolarından (nakit akış tablosu, gerçek ilan tarihi) varsa onlarla değiştirilir.
- Kottan çıkan şirketler (dl_panel_q.csv): tamamen KAP tablolarından."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd, numpy as np
F = pd.read_csv(QMJ_ROOT + 'bt/panel_q.csv')
I = pd.read_csv(QMJ_ROOT + 'ext/panel_isy.csv')
K = pd.read_csv(QMJ_ROOT + 'ext/kap_cf_survivors.csv')
DL = pd.read_csv(QMJ_ROOT + 'ext/dl_panel_q.csv')
cols = ['sat', 'bk', 'nk', 'eb', 'pt', 'su', 'bu', 'nu', 'nq', 'ak', 'cx', 'cu', 'ta', 'oz', 'mi', 'ac', 'lc', 'fb', 'wa', 're', 'ps']
old = I[I.q < 20161][['k', 'pb'] + cols + ['q', 'y', 'qq']].copy()
F = F.merge(I[I.q >= 20161][['k', 'q'] + cols], on=['k', 'q'], how='left', suffixes=('', '_i'))
nf = 0
for c in cols:
    m = F[c].isna() & F[c + '_i'].notna(); nf += m.sum(); F.loc[m, c] = F.loc[m, c + '_i']
F = F.drop(columns=[c + '_i' for c in cols])
# KAP nakit akış tabanlı ak/cx/cu (2008-2015)
K = K[K.q < 20161]
old = old.merge(K[['k', 'q', 'ak', 'cx', 'cu', 'pb', 'ta']].rename(columns={'ak': 'ak_k', 'cx': 'cx_k', 'cu': 'cu_k', 'pb': 'pb_k', 'ta': 'ta_k'}), on=['k', 'q'], how='left')
okscale = ((old.ta_k / old.ta - 1).abs() < 0.05)             # aynı tablo/birim: toplam aktif %5 içinde
print('KAP-İş ölçek/tablo uyuşmazlığı nedeniyle değiştirilmeyen çeyrek:', int((old.ta_k.notna() & ~okscale).sum()))
for c in ['ak_k', 'cx_k', 'cu_k', 'pb_k']: old.loc[~okscale, c] = np.nan
old = old.drop(columns=['ta_k'])
rep = {}
for c in ['ak', 'cx', 'cu']:
    m = old[c + '_k'].notna(); rep[c] = int(m.sum()); old.loc[m, c] = old.loc[m, c + '_k']
m = old.pb_k.notna(); rep['pb'] = int(m.sum()); old.loc[m, 'pb'] = old.loc[m, 'pb_k']
# KAP'ta olup İş'te olmayan hayatta kalan çeyrekleri: eklenmez (İş/Fintables kapsamı esas)
old = old.drop(columns=['ak_k', 'cx_k', 'cu_k', 'pb_k'])
dl = DL[['k', 'pb'] + cols + ['q', 'y', 'qq']].copy()
P = pd.concat([old, F[old.columns], dl]).sort_values(['k', 'q']).reset_index(drop=True)
P = P.drop_duplicates(['k', 'q'], keep='first')
P.to_csv(QMJ_ROOT + 'bt_long/panel_q.csv', index=False)
print('İş eski satır', len(old), '| KAP ile değişen', rep, '| 2016 dolgu', nf, '| DL satır', len(dl), 'DL şirket', dl.k.nunique(), '| toplam', len(P))
print(P.groupby('y').k.nunique().to_string())
