"""Stock-level: after bad market months, do the stocks that fell most rebound most, and is that about junk or about the price drop?
Fama-MacBeth of next-1m / next-3m return on crash-month return, Quality, 12-1 momentum, size; crash months vs all months."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd, numpy as np, json, warnings
warnings.filterwarnings('ignore')
B = QMJ_ROOT + 'bt_long/'
from bt import ols
F = pd.read_csv(B+'fac_main_TL.csv', index_col=0); F.index = F.index.astype(int)
M = pd.read_csv(B+'me_monthly.csv', usecols=['k', 'ym', 'ret', 'me']).sort_values(['k', 'ym'])
g = M.groupby('k').ret
M['f1'] = g.shift(-1)
M['f3'] = np.exp(np.log1p(g.shift(-1)) + np.log1p(g.shift(-2)) + np.log1p(g.shift(-3))) - 1
S = pd.read_csv(B+'scores_m.csv', usecols=['k', 'ym', 'Quality', 'mom', 'me'])
D = S.merge(M[['k', 'ym', 'ret', 'f1', 'f3']], on=['k', 'ym'])
D = D[D.ym.between(201106, 202608) & D.Quality.notna() & D.ret.notna() & D.me.notna()]
# market month t = holding month of factor row; stock 'ret' at ym is month-ym return. Market return of month ym:
mkt = F.MKT.copy()
q = pd.qcut(mkt, 5, labels=False)
worst = set(q[q == 0].index)
def z(s): r = s.rank(); return (r-r.mean())/r.std()

def fm(sub, y):
    rows = []
    for ym, d in sub.groupby('ym'):
        d = d[d[y].notna() & d.mom.notna()]
        if len(d) < 50: continue
        b = ols(d[y]*100, [z(d.ret), z(d.Quality), z(d.mom), np.log(d.me)])[0]
        b0 = ols(d[y]*100, [z(d.ret)])[0]
        bq = ols(d[y]*100, [z(d.Quality)])[0]
        rows.append(dict(ym=ym, crash_only=b0[1], qual_only=bq[1], crash=b[1], qual=b[2], mom=b[3]))
    P = pd.DataFrame(rows)
    return {c: (P[c].mean(), P[c].mean()/P[c].std()*np.sqrt(len(P))) for c in ['crash_only', 'qual_only', 'crash', 'qual', 'mom']}, len(P)

out = {}
for nm, sub in [('worst-quintile months', D[D.ym.isin(worst)]), ('all months', D)]:
    for y in ['f1', 'f3']:
        r, n = fm(sub, y)
        print(f'{nm:22s} {y}: n={n:3d} ' + '  '.join(f'{k} {v[0]:+.2f} ({v[1]:+.1f})' for k, v in r.items()))
        out[f'{nm}|{y}'] = {k: [float(v[0]), float(v[1])] for k, v in r.items()} | {'n': n}

# double sort in crash months: crash-return tercile x quality tercile, VW next-3m return
rows = []
for ym, d in D[D.ym.isin(worst) & D.f3.notna()].groupby('ym'):
    d = d.copy()
    d['cr'] = pd.qcut(d.ret.rank(method='first'), 3, labels=['çok düşen', 'orta', 'az düşen'])
    d['qq'] = pd.qcut(d.Quality.rank(method='first'), 3, labels=['çöp', 'orta', 'kaliteli'])
    for (a, b), e in d.groupby(['cr', 'qq']):
        rows.append(dict(ym=ym, cr=a, qq=b, f3=np.average(e.f3, weights=e.me)*100, r0=np.average(e.ret, weights=e.me)*100, n=len(e)))
T = pd.DataFrame(rows)
print('\nCrash months: VW next-3m return (%) by crash-month-return tercile x quality tercile')
print(T.pivot_table(index='cr', columns='qq', values='f3', aggfunc='mean').round(1))
print('same cells, crash-month return (%)')
print(T.pivot_table(index='cr', columns='qq', values='r0', aggfunc='mean').round(1))
print('avg n per cell', T.pivot_table(index='cr', columns='qq', values='n', aggfunc='mean').round(0))
out['dsort_f3'] = T.pivot_table(index='cr', columns='qq', values='f3', aggfunc='mean').round(2).to_dict()
out['dsort_r0'] = T.pivot_table(index='cr', columns='qq', values='r0', aggfunc='mean').round(2).to_dict()

# episodes: crash window vs following rebound window
ep = [('2018 kur şoku', (201808, 201808), (201809, 201811)),
      ('2018 sonrası toparlanma (nominal ayı piyasası)', None, (201906, 202001)),
      ('Covid', (202002, 202003), (202004, 202006)),
      ('Mart 2025', (202503, 202504), (202505, 202507)),
      ('Eylül 2026', (202609, 202609), None)]
cum = lambda s: ((1+s).prod()-1)*100
for nm, c, r in ep:
    line = nm + ': '
    for lab, w in [('düşüş', c), ('toparlanma', r)]:
        if w is None: continue
        m = (F.index >= w[0]) & (F.index <= w[1])
        line += f'| {lab} {w[0]}-{w[1]}: MKT {cum(F.MKT[m]):+.1f} QMJ {cum(F.QMJ[m]):+.1f} UMD {cum(F.UMD[m]):+.1f} D1 {cum(F.D1[m]):+.1f} D10 {cum(F.D10[m]):+.1f} '
    print(line)
json.dump(out, open(B+'dm2_out.json', 'w'), ensure_ascii=False, indent=1, default=float)
