"""İş Yatırım fiyatı olmayan hayatta kalanlar (ERBOS, ROYAL, GATEG=eski SNKRN): 2008-2017 bülten + KAP sermaye."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import sys, pandas as pd, numpy as np
sys.path.insert(0, QMJ_ROOT + 'kap')
from build_px import build_firm, monthly, corrq, xu100
from kap_panel import fixscale
items = pd.read_parquet(QMJ_ROOT + 'kap/kap_items.parquet')
D = pd.read_parquet(QMJ_ROOT + 'bulten/daily_equity.parquet', columns=['k', 't', 'close'])
X = xu100(); MON, COR = [], []
for canon, codes in [('ERBOS', ['ERBOS']), ('ROYAL', ['ROYAL']), ('GATEG', ['SNKRN'])]:
    it = fixscale(items[items.kod.astype(str).isin(codes)])
    px = D[D.k.isin(codes) & (D.t <= '2017-12-31')].assign(k=canon)
    p, log = build_firm(px[['k', 't', 'close']], it[['y', 'qq', 'ps', 'c_div']], canon)
    M = monthly(p, canon)
    bon = p.ev.str.startswith('bedelsiz') | p.ev.str.startswith('azaltim')
    fac = pd.Series(1.0, index=p.index)
    for i in p.index[bon]: fac[i] = float(p.at[i, 'ev'].split('R=')[1])
    p['econ_c'] = fac.cumprod(); e = p.groupby(p.t.dt.year * 100 + p.t.dt.month).econ_c.last()
    M['econ'] = M.ym.map(e) / e.iloc[-1]
    MON.append(M); COR.append(corrq(p, X, canon)); print(canon, len(M), 'ay', log)
pd.concat(MON).to_csv(QMJ_ROOT + 'ext/fill_px_monthly.csv', index=False)
pd.concat(COR).to_csv(QMJ_ROOT + 'ext/fill_corrq.csv', index=False)
