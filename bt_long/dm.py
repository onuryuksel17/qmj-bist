"""Daniel-Moskowitz (2016, JFE) 'Momentum crashes' tests applied to BIST QMJ / UMD.
Table 3: y = a0 + aB*IB + (b0 + IB*(bB + IU*bBU)) * Rm_e
Table 5: y = g0 + gB*IB + gv*var + gi*IB*var
IB = cumulative market return over t-24..t-1 < 0 ; IU = Rm_e(t) > 0 ; var = daily market variance over prior 126 days.
"""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd, numpy as np, json, warnings
warnings.filterwarnings('ignore')
B = QMJ_ROOT + 'bt_long/'
from bt import ols

F = pd.read_csv(B+'fac_main_TL.csv', index_col=0); F.index = F.index.astype(int)
FU = pd.read_csv(B+'fac_main_USD.csv', index_col=0); FU.index = FU.index.astype(int)
fx = pd.read_csv(B+'fx_monthly.csv').set_index('ym')
mk = pd.read_csv(B+'mkt_xu100.csv').set_index('ym')
ym_all = list(mk.index)
def prv(ym): return ym-1 if ym % 100 > 1 else ym-89

# ---- XU100 based state variables (available back to 2014)
x = pd.DataFrame(index=mk.index)
x['r'] = mk.close.pct_change()
x['rf'] = [fx.rf_m.get(prv(i)) for i in x.index]
x['re'] = (1+x.r)/(1+x.rf)-1                                  # TL excess (real-ish)
x['rusd'] = (mk.close/fx.usdtry.reindex(mk.index)).pct_change()
for c in ['r', 're', 'rusd']:
    x['c24_'+c] = np.exp(np.log1p(x[c]).rolling(24).sum())-1     # cumulative t-23..t
x['var6'] = (mk.q1.rolling(6).sum()/mk.n1.rolling(6).sum() - (mk.s1.rolling(6).sum()/mk.n1.rolling(6).sum())**2)*252
st = x.shift(1)                                                # ex ante: known at end of t-1
st.index = x.index

def run(F, ib_col, label, ys):
    d = F.copy()
    d['Rm'] = d.MKT - d.RF
    d['IB'] = (st[ib_col].reindex(d.index) < 0).astype(float)
    d['IU'] = (d.Rm > 0).astype(float)
    d['var'] = st.var6.reindex(d.index)
    vB = d.loc[d.IB == 1, 'var'].mean()
    d['IBv'] = d.IB*d['var']/vB                                 # paper's normalised panic variable
    res = {}
    for y in ys:
        yy = d[y] - (d.RF if y.startswith(('D', 'E')) else 0)
        r1 = ols(yy, [d.Rm])
        r2 = ols(yy, [d.IB, d.Rm, d.IB*d.Rm])
        r3 = ols(yy, [d.IB, d.Rm, d.IB*d.Rm, d.IB*d.IU*d.Rm])
        r5 = ols(yy, [d.IB, d['var'], d.IB*d['var']])
        r6 = ols(yy, [d.IBv])
        res[y] = dict(T1=r1, T2=r2, T3=r3, T5=r5, T6=r6,
                      cell={f'IB{b}IU{u}': (yy[(d.IB == b) & (d.IU == u)].mean()*100, int(((d.IB == b) & (d.IU == u)).sum()))
                            for b in (0, 1) for u in (0, 1)})
    return d, res

def fmt(r, k): return f'{r[0][k]:+.3f} ({r[1][k]:+.1f})'

out = {}
ys = ['QMJ', 'UMD', 'HML', 'SMB', 'QMJ_S', 'QMJ_B', 'PMJ', 'GMJ', 'SMJ', 'D1', 'D10']
for ccy, FF, ibs in [('TL', F, ['c24_re', 'c24_r']), ('USD', FU, ['c24_rusd'])]:
    for ib in ibs:
        d, res = run(FF, ib, f'{ccy}-{ib}', ys)
        print(f'\n===== {ccy} factors, bear indicator {ib}: IB=1 in {int(d.IB.sum())}/{len(d)} months; '
              f'IB&IU {int((d.IB*d.IU).sum())}')
        print(f'{"":7s} {"b0 (T1)":>16s} {"bB (T2)":>16s} {"b0 (T3)":>16s} {"bB (T3)":>16s} {"bBU (T3)":>16s} {"aB (T2)":>16s}  R2(T3)')
        for y in ys:
            r1, r2, r3 = res[y]['T1'], res[y]['T2'], res[y]['T3']
            print(f'{y:7s} {fmt(r1,1):>16s} {fmt(r2,3):>16s} {fmt(r3,2):>16s} {fmt(r3,3):>16s} {fmt(r3,4):>16s} {fmt(r2,1):>16s}  {r3[2]:.2f}')
        print(' cells: mean %/month (n)')
        for y in ['QMJ', 'UMD', 'HML', 'D1', 'D10']:
            print('  ', y, {k: (round(v[0], 2), v[1]) for k, v in res[y]['cell'].items()})
        print(' Table-5 style (IB, var, IB*var):')
        for y in ['QMJ', 'UMD', 'HML']:
            r = res[y]['T5']; r6 = res[y]['T6']
            print(f'   {y}: gB {fmt(r,1)}  gv {fmt(r,2)}  gint {fmt(r,3)} | IBv only: g0 {fmt(r6,0)} gIBv {fmt(r6,1)}')
        out[f'{ccy}_{ib}'] = {y: dict(T3=[list(map(float, res[y]['T3'][0])), list(map(float, res[y]['T3'][1]))],
                                       T2=[list(map(float, res[y]['T2'][0])), list(map(float, res[y]['T2'][1]))],
                                       cell=res[y]['cell']) for y in ys}
        out[f'{ccy}_{ib}']['nIB'] = int(d.IB.sum()); out[f'{ccy}_{ib}']['nIBIU'] = int((d.IB*d.IU).sum())
        if ccy == 'TL' and ib == 'c24_re': D_main = d

# ---- correlation QMJ vs UMD by state
d = D_main
for nm, m in [('bear (IB=1)', d.IB == 1), ('bull (IB=0)', d.IB == 0), ('all', d.IB >= 0)]:
    print(f'corr(QMJ,UMD) {nm}: {d.QMJ[m].corr(d.UMD[m]):.2f}  n={int(m.sum())}')
out['corr'] = {nm: float(d.QMJ[m].corr(d.UMD[m])) for nm, m in [('bear', d.IB == 1), ('bull', d.IB == 0)]}

# ---- after the worst market months: does junk rebound? (nominal market, as in analysis.py)
ex = F.MKT
q = pd.qcut(ex, 5, labels=False)
idx = list(F.index)
rows = []
for h in (1, 3, 6):
    fq = pd.Series({i: np.prod(1+F.QMJ.iloc[j+1:j+1+h])-1 for j, i in enumerate(idx) if j+h < len(idx)})
    fu = pd.Series({i: np.prod(1+F.UMD.iloc[j+1:j+1+h])-1 for j, i in enumerate(idx) if j+h < len(idx)})
    fm = pd.Series({i: np.prod(1+F.MKT.iloc[j+1:j+1+h])-1 for j, i in enumerate(idx) if j+h < len(idx)})
    w = q.reindex(fq.index) == 0
    rows.append(dict(h=h, n=int(w.sum()), QMJ_after_worst=fq[w].mean()*100, QMJ_uncond=fq.mean()*100,
                     UMD_after_worst=fu[w].mean()*100, UMD_uncond=fu.mean()*100, MKT_after_worst=fm[w].mean()*100))
A = pd.DataFrame(rows).set_index('h').round(2); print('\nAfter worst-quintile market months (cum. % over next h months)\n', A)
out['after_worst'] = A.reset_index().to_dict('records')

# ---- holdings: are losers = junk in bear states? beta of loser vs winner terciles (ex ante FP beta)
S = pd.read_csv(B+'scores_m.csv', usecols=['k', 'ym', 'me', 'mom', 'beta', 'Quality'])
S = S[S.ym.between(201106, 202608) & S.Quality.notna() & S.mom.notna() & S.beta.notna()]
S['IB'] = S.ym.map(lambda t: float(st.c24_re.get(t+1 if t % 100 < 12 else (t//100+1)*100+1, np.nan) < 0))  # state for holding month
rr = []
for ym, g in S.groupby('ym'):
    jq, qq = g.Quality.quantile([.3, .7]); lm, wm = g.mom.quantile([.3, .7])
    junk, qual = g.Quality <= jq, g.Quality >= qq
    los, win = g.mom <= lm, g.mom >= wm
    vw = lambda m: np.average(g.beta[m], weights=g.me[m])
    rr.append(dict(ym=ym, IB=g.IB.iloc[0], los_in_junk=(los & junk).sum()/los.sum(), win_in_qual=(win & qual).sum()/win.sum(),
                   b_los=vw(los), b_win=vw(win), b_junk=vw(junk), b_qual=vw(qual),
                   rank_corr=g.Quality.corr(g.mom, method='spearman')))
H = pd.DataFrame(rr)
Hs = H.groupby('IB')[['los_in_junk', 'win_in_qual', 'b_los', 'b_win', 'b_junk', 'b_qual', 'rank_corr']].mean().round(3)
Hs['n'] = H.groupby('IB').size()
print('\nHoldings overlap and VW ex-ante beta by state (IB of holding month)\n', Hs)
out['holdings'] = Hs.reset_index().to_dict('records')
json.dump(out, open(B+'dm_out.json', 'w'), ensure_ascii=False, indent=1, default=float)
