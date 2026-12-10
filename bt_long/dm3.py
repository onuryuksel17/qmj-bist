"""Momentum inside quality halves: does the momentum crash live among junk losers?"""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd, numpy as np, json, warnings
warnings.filterwarnings('ignore')
B = QMJ_ROOT + 'bt_long/'
from bt import S, wavg, ols
F = pd.read_csv(B+'fac_main_TL.csv', index_col=0); F.index = F.index.astype(int)
R = 'ret1'
rows = {}
for ym, d in S[S.ym >= 201106].groupby('ym'):
    d = d[d.Quality.notna() & d.mom.notna()]
    big = d.me >= d.me.quantile(0.8)
    qh = d.Quality >= d.Quality.median()
    r = {}
    for nm, half in (('UMD_kal', qh), ('UMD_cop', ~qh), ('UMD_all', qh | ~qh)):
        x = d[half]; bm = big[x.index]
        lo, hi = x.mom.quantile(0.3), x.mom.quantile(0.7)
        p = {}
        for sz, m in (('S', ~bm), ('B', bm)):
            xs = x[m]; p[sz+'H'] = wavg(xs[xs.mom >= hi], R, 'me'); p[sz+'L'] = wavg(xs[xs.mom <= lo], R, 'me')
        r[nm] = 0.5*(p['SH']+p['BH']) - 0.5*(p['SL']+p['BL'])
        r[nm+'_L'] = 0.5*(p['SL']+p['BL']); r[nm+'_W'] = 0.5*(p['SH']+p['BH'])
    rows[int(d.rym.iloc[0])] = r
U = pd.DataFrame(rows).T.reindex(F.index)
U['QMJ'] = F.QMJ; U['MKT'] = F.MKT
cum = lambda s: ((1+s).prod()-1)*100
print(f'{"":9s} {"ort %/ay":>9s} {"t":>5s} {"3F alfa":>8s} {"t":>5s} {"corr QMJ":>8s} {"2019H2":>7s} {"Covid düş":>9s} {"Covid top":>9s} {"Eyl26":>6s} {"2022":>6s}')
out = {}
for c in ['UMD_all', 'UMD_kal', 'UMD_cop']:
    y = U[c]; a = ols(y, [F.MKT-F.RF, F.SMB, F.HML])
    w = lambda a_, z_: cum(y[(y.index >= a_) & (y.index <= z_)])
    v = dict(mean=y.mean()*100, t=y.mean()/y.std()*np.sqrt(y.count()), a3=a[0][0]*100, ta3=a[1][0], corr=y.corr(U.QMJ),
             h2019=w(201906, 202001), cv_d=w(202002, 202003), cv_r=w(202004, 202006), s26=w(202609, 202609), y22=w(202201, 202212))
    out[c] = v
    print(f'{c:9s} {v["mean"]:9.2f} {v["t"]:5.1f} {v["a3"]:8.2f} {v["ta3"]:5.1f} {v["corr"]:8.2f} {v["h2019"]:7.1f} {v["cv_d"]:9.1f} {v["cv_r"]:9.1f} {v["s26"]:6.1f} {v["y22"]:6.1f}')
print('\nLegs, 2019H2 cum %: ', {c: round(cum(U[c][(U.index >= 201906) & (U.index <= 202001)]), 1) for c in ['UMD_kal_W', 'UMD_kal_L', 'UMD_cop_W', 'UMD_cop_L']})
print('Legs, Covid rebound cum %: ', {c: round(cum(U[c][(U.index >= 202004) & (U.index <= 202006)]), 1) for c in ['UMD_kal_W', 'UMD_kal_L', 'UMD_cop_W', 'UMD_cop_L']})
print('worst 5 months of each:')
for c in ['UMD_all', 'UMD_kal', 'UMD_cop']:
    print(' ', c, (U[c].nsmallest(5)*100).round(1).to_dict())
U.to_csv(B+'umd_by_quality.csv')
json.dump(out, open(B+'dm3_out.json', 'w'), indent=1, default=float)
