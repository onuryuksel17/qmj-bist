"""Additional AFP-style analyses: EW QMJ, sector-neutral QMJ, factor loadings, QMJ+HML, future fundamentals,
price-of-quality with extra controls, local stress conditioning, small-dividend bound."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd, numpy as np, json, warnings
warnings.filterwarnings('ignore')
B = QMJ_ROOT + 'bt_long/'
import bt
from bt import ols, nxt
S0 = bt.S.copy()                              # scores + ret1, rym (formation 201706..)
F = pd.read_csv(B+'fac_main_TL.csv', index_col=0)
fx = pd.read_csv(B+'fx_monthly.csv').set_index('ym')
mk = pd.read_csv(B+'mkt_xu100.csv').set_index('ym')
out = {}

def wavg(x, r, w):
    x = x[[r, w]].dropna(); return np.average(x[r], weights=x[w]) if len(x) else np.nan

def qmj_series(S, Q, comps=None, ew=False, R='ret1', start=201106):
    res = {}
    for ym, d in S[(S.ym >= start) & S.ret1.notna()].groupby('ym'):
        big = d.me >= d.me.quantile(0.8)
        row = {}
        for nm, var in [('QMJ', Q)] + list((comps or {}).items()):
            x = d[d[var].notna()]; bm = big[x.index]
            lo, hi = x[var].quantile(0.3), x[var].quantile(0.7)
            cell = {}
            for sz, m in (('S', ~bm), ('B', bm)):
                xs = x[m]
                for side, mm in (('H', xs[var] >= hi), ('L', xs[var] <= lo)):
                    xx = xs[mm]
                    cell[sz+side] = xx[R].mean() if ew else wavg(xx, R, 'me')
            row[nm] = 0.5*(cell['SH']+cell['BH']) - 0.5*(cell['SL']+cell['BL'])
        res[nxt(ym)] = row
    return pd.DataFrame(res).T

def stats(y, name):
    y = y.reindex(F.index).astype(float)
    ex = F.MKT - F.RF
    a1 = ols(y, [ex]); a3 = ols(y, [ex, F.SMB, F.HML]); a4 = ols(y, [ex, F.SMB, F.HML, F.UMD])
    return dict(port=name, ret=y.mean()*100, t=y.mean()/y.std()*np.sqrt(y.count()), SR=y.mean()/y.std()*np.sqrt(12),
                a_capm=a1[0][0]*100, t_capm=a1[1][0], a_3f=a3[0][0]*100, t_3f=a3[1][0], a_4f=a4[0][0]*100, t_4f=a4[1][0], n=y.count())

rows = [stats(F.QMJ, 'QMJ (ana, VW)')]
# 1. equal-weighted QMJ
E = qmj_series(S0, 'Quality', {'PMJ': 'Prof', 'GMJ': 'Growth', 'SMJ': 'Safety'}, ew=True)
rows += [stats(E.QMJ, 'QMJ eşit ağırlıklı'), stats(E.PMJ, 'PMJ EW'), stats(E.GMJ, 'GMJ EW'), stats(E.SMJ, 'SMJ EW')]
# 2. sector-neutral QMJ
SN = qmj_series(S0, 'Quality_sn', {'PMJ': 'Prof_sn', 'GMJ': 'Growth_sn', 'SMJ': 'Safety_sn'})
SNe = qmj_series(S0, 'Quality_sn', ew=True)
rows += [stats(SN.QMJ, 'QMJ sektör nötr VW'), stats(SNe.QMJ, 'QMJ sektör nötr EW'),
         stats(SN.PMJ, 'PMJ sektör nötr'), stats(SN.GMJ, 'GMJ sektör nötr'), stats(SN.SMJ, 'SMJ sektör nötr')]
# 8. small-dividend bound: treat ALL small (<=1.5%) dividends from 2022 on as unadjusted
c = pd.read_csv(B+'ca_all.csv').rename(columns={'div': 'dv'})
c['ym'] = c.date.str[:4].astype(int)*100 + c.date.str[5:7].astype(int)
sd = c[(c.r == 0) & (c.b == 0) & (c.split > 1) & (c.split <= 1.015) & (c.ym >= 202201)].groupby(['kod', 'ym']).split.prod()
Sa = S0.copy()
f = Sa.set_index(['k', 'rym']).index.map(lambda t: sd.get(t, 1.0))
Sa['ret1'] = (1+Sa.ret1)*np.asarray(f) - 1
print('small-div firm-months adjusted:', int((np.asarray(f) > 1).sum()))
A = qmj_series(Sa, 'Quality')
rows += [stats(A.QMJ, 'QMJ, küçük temettüler eklenmiş (üst sınır)')]
R = pd.DataFrame(rows).set_index('port'); R.to_csv(B+'robust_table.csv')
pd.set_option('display.width', 220); print(R.round(2).to_string())
out['robust'] = R.round(3).reset_index().to_dict(orient='records')

# 5. factor loadings of QMJ (and its correlation with other factors)
ex = F.MKT - F.RF
for nm, X in [('MKT', [ex]), ('3F', [ex, F.SMB, F.HML]), ('4F', [ex, F.SMB, F.HML, F.UMD])]:
    b = ols(F.QMJ, X); print(nm, 'loadings', np.round(b[0], 3), 't', np.round(b[1], 2), 'R2', round(b[2], 3))
    out['load_'+nm] = [list(np.round(b[0], 4)), list(np.round(b[1], 2)), round(b[2], 3)]
print('factor correlations\n', F[['QMJ', 'HML', 'SMB', 'UMD']].assign(MKT=ex).corr().round(2))

# 6. QMJ + HML combination
sr = lambda y: y.mean()/y.std()*np.sqrt(12)
combo = 0.5*F.QMJ + 0.5*F.HML
print('Sharpe QMJ', round(sr(F.QMJ), 2), 'HML', round(sr(F.HML), 2), '50/50', round(sr(combo), 2), 'corr', round(F.QMJ.corr(F.HML), 2))
ac = ols(combo, [ex, F.SMB, F.UMD]); print('50/50 alpha vs MKT,SMB,UMD', round(ac[0][0]*100, 2), 't', round(ac[1][0], 2))
out['combo'] = dict(sr_qmj=sr(F.QMJ), sr_hml=sr(F.HML), sr_combo=sr(combo), corr=F.QMJ.corr(F.HML))

# 7. local stress conditioning: change in XU100 realized vol & TRY depreciation in the return month
vol = np.sqrt((mk.q1 - mk.s1**2/mk.n1)/(mk.n1-1)*252)
dvol = vol.diff()
dep = fx.usdtry.pct_change()
vx = pd.read_csv(B+'vix_monthly.csv').set_index('ym').vix
Z = pd.DataFrame({'QMJ': F.QMJ, 'dvol': dvol.reindex(F.index), 'dep': dep.reindex(F.index), 'dvix': vx.diff().reindex(F.index), 'ex': ex}).dropna()
for v in ['dvol', 'dep', 'dvix']:
    b = ols(Z.QMJ*100, [Z[v]*100]); b2 = ols(Z.QMJ*100, [Z[v]*100, Z.ex*100])
    print(v, 'slope', round(b[0][1], 3), 't', round(b[1][1], 2), '| controlling MKT:', round(b2[0][1], 3), 't', round(b2[1][1], 2))
    q = pd.qcut(Z[v], 5, labels=False)
    print('   QMJ by quintile of', v, (Z.groupby(q).QMJ.mean()*100).round(2).tolist(), ' mean', v, (Z.groupby(q)[v].mean()*100).round(1).tolist())
    if v == 'dvix':
        b3 = ols(Z.QMJ*100, [Z.dvix, Z.dep*100, Z.ex*100]); print('   dvix with dep & MKT controls:', np.round(b3[0][1:], 3), 't', np.round(b3[1][1:], 2))
        b4 = ols(Z.QMJ*100, [Z.dvix]); print('   slope per VIX point', round(b4[0][1], 3), 't', round(b4[1][1], 2))
        out['vix_multi'] = [list(np.round(b3[0], 4)), list(np.round(b3[1], 2))]; out['vix_pt'] = [b4[0][1], b4[1][1]]
    out['stress_'+v] = dict(slope=b[0][1], t=b[1][1], slope_ctrl=b2[0][1], t_ctrl=b2[1][1], quint=(Z.groupby(q).QMJ.mean()*100).round(2).tolist(),
                            xq=(Z.groupby(q)[v].mean()*100).round(1).tolist())

# 3. future fundamentals by quality decile (cross-sectional percentile ranks, inflation-neutral)
X = S0[S0.Quality.notna()][['k', 'ym', 'Quality']].copy()
X['mi'] = (X.ym//100)*12 + X.ym % 100
X['dec'] = X.groupby('ym').Quality.transform(lambda s: pd.qcut(s.rank(method='first'), 10, labels=False)+1)
V = ['GPOA', 'ROE', 'CFOA', 'GMAR', 'LEV', 'EVOL', 'BAB']
Y = S0[['k', 'ym'] + V].copy()
Y['mi'] = (Y.ym//100)*12 + Y.ym % 100
for v in V: Y[v] = Y.groupby('ym')[v].rank(pct=True)
fut = {}
for h in (0, 12, 36, 60):
    Yh = Y.copy(); Yh['mi'] -= h
    j = X.merge(Yh[['k', 'mi'] + V], on=['k', 'mi'])
    g = j.groupby('dec')[V].mean()
    fut[h] = g.loc[[1, 10]]
    fut[h].index = [f'D1 t+{h}', f'D10 t+{h}']
FF = pd.concat(fut.values()); print('Future fundamentals (cross-sectional percentile, 0.5=median)\n', FF.round(2))
FF.to_csv(B+'future_fundamentals.csv')
out['future'] = FF.round(3).reset_index().to_dict(orient='records')

# 4. price of quality with extra controls: log ME, momentum, dividend payer, log age
first = pd.read_csv(B+'me_monthly.csv').query('n1 > 0').groupby('k').ym.min()
c['dvp'] = (c.dv > 0)
divs = c[c.dvp][['kod', 'ym']]
def z(s): r = s.rank(); return (r-r.mean())/r.std()
rows = []
u = pd.read_csv(B+'univ.csv').set_index('k')
for ym, d in S0[(S0.ym >= 201106) & (S0.ym <= 202608)].groupby('ym'):
    d = d[(d.PB > 0) & d.Quality.notna()].copy()
    lo = ym - 100
    payers = set(divs[(divs.ym > lo) & (divs.ym <= ym)].kod)
    d['payer'] = d.k.isin(payers).astype(float)
    f0 = d.k.map(first); d['age'] = np.log(1 + ((ym//100)*12 + ym % 100) - ((f0//100)*12 + f0 % 100))
    d['lme'] = np.log(d.me)
    d = d.dropna(subset=['mom'])
    y = z(np.log(d.PB))
    secd = pd.get_dummies(d.k.map(u.s), drop_first=True).astype(float)
    r1 = ols(y, [d.Quality, d.lme, d.mom, d.payer, d.age])
    r2 = ols(y, [d.Quality, d.lme, d.mom, d.payer, d.age] + [secd[c_] for c_ in secd.columns])
    rows.append(dict(ym=ym, b=r1[0][1], bme=r1[0][2], bmom=r1[0][3], bpay=r1[0][4], bage=r1[0][5], R=r1[2], b_ind=r2[0][1], R_ind=r2[2]))
P = pd.DataFrame(rows).set_index('ym')
fm = lambda s: (round(s.mean(), 3), round(s.mean()/s.std()*np.sqrt(len(s)), 1))
print('PoQ with controls (Fama-MacBeth):', {c_: fm(P[c_]) for c_ in ['b', 'bme', 'bmom', 'bpay', 'bage', 'b_ind']}, 'R2', P[['R', 'R_ind']].mean().round(3).to_dict())
out['poq_ctrl'] = {c_: fm(P[c_]) for c_ in ['b', 'bme', 'bmom', 'bpay', 'bage', 'b_ind']}; out['poq_ctrl_R2'] = P[['R', 'R_ind']].mean().round(3).to_dict()
json.dump(out, open(B+'robust_out.json', 'w'), ensure_ascii=False, indent=1, default=float)

# 9. Turkey 5y CDS (investing.com, user-supplied) conditioning
cds = pd.read_csv(B+'cds_monthly.csv').set_index('ym').cds
Zc = pd.DataFrame({'q': F.QMJ*100, 'dc': cds.diff().reindex(F.index), 'dv': vx.diff().reindex(F.index),
                   'dep': dep.reindex(F.index)*100, 'ex': ex*100}).dropna()
for nm, Xc in [('dCDS', [Zc.dc]), ('dCDS+MKT', [Zc.dc, Zc.ex]), ('dCDS+dep+MKT', [Zc.dc, Zc.dep, Zc.ex]), ('dCDS+dep+dVIX+MKT', [Zc.dc, Zc.dep, Zc.dv, Zc.ex])]:
    b = ols(Zc.q, Xc); print('CDS', nm, np.round(b[0][1:], 3), 't', np.round(b[1][1:], 2)); out['cds_'+nm] = [list(np.round(b[0], 4)), list(np.round(b[1], 2))]
qc = pd.qcut(Zc.dc, 5, labels=False)
out['cds_quint'] = [Zc.groupby(qc).q.mean().round(2).tolist(), Zc.groupby(qc).dc.mean().round(0).tolist()]
print('QMJ by dCDS quintile', out['cds_quint'])
json.dump(out, open(B+'robust_out.json', 'w'), ensure_ascii=False, indent=1, default=float)
