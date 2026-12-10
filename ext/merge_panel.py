"""Merge İş Yatırım quarters (2008-2016) into the Fintables panel (2016Q1+).
Fintables wins wherever it has a value; İş Yatırım fills pre-2016 quarters and 2016 TTM gaps."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd, numpy as np
F = pd.read_csv(QMJ_ROOT + 'bt/panel_q.csv')          # original Fintables panel (untouched copy)
I = pd.read_csv(QMJ_ROOT + 'ext/panel_isy.csv')
cols = ['sat', 'bk', 'nk', 'eb', 'pt', 'su', 'bu', 'nu', 'nq', 'ak', 'cx', 'cu', 'ta', 'oz', 'mi', 'ac', 'lc', 'fb', 'wa', 're', 'ps']
old = I[I.q < 20161][['k', 'pb'] + cols + ['q', 'y', 'qq']]
# 2016 gaps: fill NaN Fintables fields from İş Yatırım
F = F.merge(I[I.q >= 20161][['k', 'q'] + cols], on=['k', 'q'], how='left', suffixes=('', '_i'))
nf = 0
for c in cols:
    m = F[c].isna() & F[c+'_i'].notna(); nf += m.sum()
    F.loc[m, c] = F.loc[m, c+'_i']
F = F.drop(columns=[c+'_i' for c in cols])
P = pd.concat([old, F[old.columns]]).sort_values(['k', 'q']).reset_index(drop=True)
P.to_csv(QMJ_ROOT + 'bt_long/panel_q.csv', index=False)
print('old rows', len(old), 'firms', old.k.nunique(), '| 2016 fills', nf, '| total', len(P))
print(P.groupby('y').k.nunique().to_string())
