"""QMJ BIST backtest - monthly point-in-time quality scores (Asness-Frazzini-Pedersen definitions).
Output: scores_m.csv  (one row per firm x formation month)
"""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd, numpy as np, warnings
warnings.filterwarnings('ignore')
B = QMJ_ROOT + 'bt_long/'
pos = lambda s: s.where(s > 0)

# ------------------------------------------------------------------ 1. quarterly panel
P = pd.read_csv(B+'panel_q.csv')
P['qi'] = P.y*4 + P.qq - 1
FL = ['sat', 'bk', 'nk', 'eb', 'pt', 'su', 'bu', 'nu', 'ak', 'cx', 'cu']

# 2023Q1-Q3 TTM = TTM(22Q4) + cum(23Qx) - cum(22Qx)
fb = pd.read_csv(B+'fb2223.csv')
f22 = fb[fb.y == 2022].set_index('k'); f23 = fb[fb.y == 2023].set_index('k')
t224 = P[P.q == 20224].set_index('k')
nfill = 0
for x in (1, 2, 3):
    idx = P.index[P.q == 20230+x]
    for v in FL:
        est = t224[v] + f23[f'{v}{x}'] - f22[f'{v}{x}']
        cur = P.loc[idx, v]
        new = P.loc[idx, 'k'].map(est)
        m = cur.isna() & new.notna()
        P.loc[idx[m.values], v] = new[m].values
        nfill += m.sum()
print('2023 TTM fills', nfill)

# full (k, qi) grid so that shift(n) == n quarters back
grid = pd.MultiIndex.from_product([P.k.unique(), range(P.qi.min(), P.qi.max()+1)], names=['k', 'qi'])
Q = P.set_index(['k', 'qi']).reindex(grid).reset_index()
Q['y'] = Q.qi//4; Q['qq'] = Q.qi % 4 + 1; Q['q'] = Q.y*10 + Q.qq
g = Q.groupby('k')
sh = lambda c, n: g[c].shift(n)

# missing single-quarter net income: nq_q = TTM_q - TTM_{q-1} + nq_{q-4}
for _ in range(3):
    est = Q.nk - sh('nk', 1) + sh('nq', 4)
    Q['nq'] = Q.nq.fillna(est); g = Q.groupby('k')

# quarter-end FX and USD rf
fx = pd.read_csv(B+'fx_monthly.csv')
fx['y'] = fx.ym//100; fx['mo'] = fx.ym % 100
qfx = fx[fx.mo % 3 == 0].copy(); qfx['qi'] = qfx.y*4 + qfx.mo//3 - 1
Q = Q.merge(qfx[['qi', 'usdtry', 'tb3m_pct']], on='qi', how='left')
Q['rfa'] = Q.tb3m_pct/100   # annual USD rf for residual income
for c in ['ta', 'oz']:
    Q[c+'u'] = Q[c]/Q.usdtry*10     # 1e4 TL -> 1e3 USD (panel USD unit)
Q['cfu'] = Q.nu + Q.cu.fillna(0) * 0 + Q.cu   # nu + (dp+wc+capex) in USD
Q['cfu'] = Q.nu + Q.cu

# economic share index at quarter end (from monthly ME file)
M = pd.read_csv(B+'me_monthly.csv')
eq = M[M.ym % 100 % 3 == 0][['k', 'ym', 'econ']].copy()
eq['qi'] = (eq.ym//100)*4 + (eq.ym % 100)//3 - 1
Q = Q.merge(eq[['k', 'qi', 'econ']], on=['k', 'qi'], how='left')
Q = Q.sort_values(['k', 'qi']).reset_index(drop=True)
g = Q.groupby('k')
sh = lambda c, n: g[c].shift(n)

for c in ['fb', 'cx', 'mi']:
    Q[c+'0'] = Q[c].fillna(0)
Q['mi0'] = Q.mi0.clip(lower=0)
Q['te'] = Q.oz + Q.mi0

# ---- profitability
Q['GPOA'] = Q.bk/Q.ta
Q['ROE'] = Q.nk/pos(Q.oz)
Q['ROA'] = Q.nk/Q.ta
Q['CFOA'] = (Q.nk + Q.ak + Q.cx0)/Q.ta
Q['GMAR'] = Q.bk/pos(Q.sat)
Q['ACC'] = Q.ak/Q.ta          # = (DP - dWC)/TA  (cash-flow statement sign)

# ---- growth: residual, per share, USD, horizon L years (longest available <=5)
def growth(L):
    n = 4*L
    D = Q.econ/sh('econ', n)                 # economic share growth t0 -> t
    D1 = sh('econ', 4)/sh('econ', n)          # t0 -> t-1y
    ta0, oz0, sa0 = sh('tau', n), sh('ozu', n), sh('su', n)
    tal, ozl = sh('tau', 4), sh('ozu', 4)     # t-1y (residual-income charge)
    ta0l = sh('tau', n+4).fillna(ta0); oz0l = sh('ozu', n+4).fillna(oz0)
    rf, rf0 = Q.rfa, sh('rfa', n)
    def res(xt, x0, a_l, a0_l):
        return (xt/D - rf*a_l/D1) - (x0 - rf0*a0_l)
    out = pd.DataFrame({
        'dGPOA': res(Q.bu, sh('bu', n), tal, ta0l)/pos(ta0),
        'dROE': res(Q.nu, sh('nu', n), ozl, oz0l)/pos(oz0),
        'dROA': res(Q.nu, sh('nu', n), tal, ta0l)/pos(ta0),
        'dCFOA': res(Q.cfu, sh('cfu', n), tal, ta0l)/pos(ta0),
        'dGMAR': (Q.bu/D - sh('bu', n))/pos(sa0)})
    return out
GV = ['dGPOA', 'dROE', 'dROA', 'dCFOA', 'dGMAR']
Q['gL'] = np.nan
for c in GV: Q[c] = np.nan
for L in (5, 4, 3, 2, 1):           # fill with longest horizon first
    gL = growth(L)
    ok = gL.notna().sum(axis=1) >= 3
    take = ok & Q.gL.isna()
    for c in GV: Q.loc[take, c] = gL.loc[take, c]
    Q.loc[take, 'gL'] = L

# ---- quarter-based safety parts
Q['LEV'] = -(Q.fb0 + Q.mi0)/Q.ta
Q['qroe'] = Q.nq/pos(Q.oz)
r = Q.groupby('k').qroe.rolling(20, min_periods=12).std().reset_index(level=0, drop=True)
Q['EVOL'] = -r
Q['nul'] = sh('nu', 4)
Q['WCz'] = Q.ac - Q.lc + Q.wa

# ---- availability date (point in time)
def avail(r):
    pe = pd.Timestamp(int(r.y), int(r.qq)*3, 1) + pd.offsets.MonthEnd(0)
    lag = {1: 50, 2: 70, 3: 50, 4: 75}[int(r.qq)]
    if pd.isna(r.pb): return pe + pd.Timedelta(days=lag)
    d = pd.to_datetime(str(int(r.pb)), format='%Y%m%d')
    if d <= pe: return pe + pd.Timedelta(days=lag)      # placeholder (period-end) date
    return d
Q = Q[Q.ta.notna()].copy()
Q['av'] = Q.apply(avail, axis=1)
Q.to_csv(B+'quarter_vars.csv', index=False)

# ------------------------------------------------------------------ 2. monthly market data
M = M.sort_values(['k', 'ym'])
M['T'] = pd.to_datetime((M.ym*100+1).astype(str)) + pd.offsets.MonthEnd(0)
mk = pd.read_csv(B+'mkt_xu100.csv')
# remove unadjusted bonus/rights jumps (Fintables lag, 2026) from daily return moments
EVF = pd.read_csv(B+'ev_flags.csv'); EVM = pd.read_csv(B+'evmonths.csv')
J = EVF[(EVF.how == 'jump')].groupby(['kod', 'jym']).ls.sum().reset_index()
J = J.merge(EVM[['kod', 'ym', 'mnr', 'mxr']], left_on=['kod', 'jym'], right_on=['kod', 'ym'])
J['robs'] = np.where(J.ls > 0, np.log(J.mnr), np.log(J.mxr))
J = J.rename(columns={'kod': 'k'})[['k', 'ym', 'ls', 'robs']]
M = M.merge(J, on=['k', 'ym'], how='left')
fx_ = J.ls.notna() if False else M.ls.notna()
# px_monthly used the series 2(u+u^3/3+u^5/5) for log returns -> remove exactly that value, add the true day return
uu = (np.exp(M.robs) - 1)/(np.exp(M.robs) + 1)
rpx = 2*(uu + uu**3/3 + uu**5/5)
rtrue = M.robs + M.ls
M.loc[fx_, 's1'] += (rtrue - rpx)[fx_]
M.loc[fx_, 'q1'] += (rtrue**2 - rpx**2)[fx_]
print('jump-corrected firm-months:', int(fx_.sum()))
for c in ['n1', 's1', 'q1']:
    M[c+'_12'] = M.groupby('k')[c].transform(lambda s: s.rolling(12, min_periods=12).sum())
    mk[c+'_12'] = mk[c].rolling(12).sum()
M = M.merge(mk[['ym', 'n1_12', 's1_12', 'q1_12']].rename(columns=lambda c: c.replace('_12', 'm') if c != 'ym' else c), on='ym', how='left')
var = lambda n, s, q: (q - s*s/n)/(n-1)
M['sdi'] = np.sqrt(var(M.n1_12, M.s1_12, M.q1_12)).where(M.n1_12 >= 120)
M['sdm'] = np.sqrt(var(M.n1m, M.s1m, M.q1m))

# 5y 3-day overlapping correlation from quarterly sums: window = 20 completed quarters
C = pd.read_csv(B+'corr3d.csv')
rows = []
for j in range(1, 9):
    x = C[['k', 'b'] + [f'{a}{j}' for a in ['n3', 'sx', 'xx', 'sy', 'yy', 'xy']]].copy()
    x.columns = ['k', 'b', 'n', 'sx', 'xx', 'sy', 'yy', 'xy']
    x['qi'] = (2014 + 2*x.b + (j-1)//4)*4 + (j-1) % 4
    rows.append(x.dropna(subset=['n']))
C = pd.concat(rows).drop(columns='b')
# pre-2014 quarters (2005-2013) from the long-sample pull (base year 2005)
# 2008-2017 quarters from İş Yatırım daily data (4-decimal adjusted closes), Fintables from 2018
CO = pd.read_csv(QMJ_ROOT + 'ext/isy_corrq.csv')[['k', 'qi', 'n', 'sx', 'xx', 'sy', 'yy', 'xy']]
CD = pd.read_csv(QMJ_ROOT + 'ext/dl_corrq.csv')[['k', 'qi', 'n', 'sx', 'xx', 'sy', 'yy', 'xy']]
CF = pd.read_csv(QMJ_ROOT + 'ext/fill_corrq.csv')[['k', 'qi', 'n', 'sx', 'xx', 'sy', 'yy', 'xy']]
CF = CF[(CF.qi >= 2008*4) & (CF.qi < 2018*4) & ~CF.set_index(['k', 'qi']).index.isin(list(zip(CO.k, CO.qi)))]
CO = CO[~CO.k.isin(CD.k.unique())]; C = C[~C.k.isin(CD.k.unique())]
C = pd.concat([CO[(CO.qi >= 2008*4) & (CO.qi < 2018*4)], CF, C[C.qi >= 2018*4], CD[CD.qi >= 2008*4]])
cg = pd.MultiIndex.from_product([C.k.unique(), range(C.qi.min(), C.qi.max()+1)], names=['k', 'qi'])
C = C.set_index(['k', 'qi']).reindex(cg).fillna(0)
for _, r in J.iterrows():               # quarter containing an unadjusted jump: drop it from the 5y window
    key = (r.k, (r.ym//100)*4 + (r.ym % 100 - 1)//3)
    if key in C.index:
        C.loc[key, ['n', 'sx', 'xx', 'sy', 'yy', 'xy']] = 0.0
C = C.reset_index()
for c in ['n', 'sx', 'xx', 'sy', 'yy', 'xy']:
    C[c+'5'] = C.groupby('k')[c].transform(lambda s: s.rolling(20, min_periods=1).sum())
n = C.n5
C['rho'] = (n*C.xy5 - C.sx5*C.sy5)/np.sqrt((n*C.xx5 - C.sx5**2)*(n*C.yy5 - C.sy5**2))
C.loc[C.n5 < 750, 'rho'] = np.nan
# month-end T uses last COMPLETED quarter (qi of quarter containing T, if T is quarter end; else previous)
M['qi_c'] = (M.ym//100)*4 + (M.ym % 100)//3 - 1
M = M.merge(C[['k', 'qi', 'rho']].rename(columns={'qi': 'qi_c', 'rho': 'rho_q'}), on=['k', 'qi_c'], how='left')
# monthly 5y window (exact calendar window ending at month-end T) from corr_monthly.csv; quarterly version as fallback
RM = pd.read_csv(B+'corr_monthly.csv')[['k', 'ym', 'rho']].rename(columns={'rho': 'rho_m'})
M = M.merge(RM, on=['k', 'ym'], how='left')
jfirst = J.groupby('k').ym.min()
after_jump = M.ym >= M.k.map(jfirst).fillna(999999)
M['rho'] = np.where(after_jump, M.rho_q, M.rho_m.fillna(M.rho_q))
# corr_monthly windows were built from 2014 data only -> before 2019 use the full 20-quarter window (data from 2005)
M.loc[M.ym < 202301, 'rho'] = M.loc[M.ym < 202301, 'rho_q']
M.loc[M.rho_q.isna() & M.rho_m.isna(), 'rho'] = np.nan
M[['k', 'ym', 'rho_q', 'rho_m']].to_csv(B+'rho_compare.csv', index=False)
M['beta'] = 0.6*M.rho*M.sdi/M.sdm + 0.4
M['BAB'] = -M.beta

# momentum (t-12..t-2) and next-month return
M = M.sort_values(['k', 'ym'])
gm = M.groupby('k')
M['ret1'] = gm.ret.shift(-1)
lr = np.log1p(M.ret)
M['mom'] = np.expm1(lr.groupby(M.k).transform(lambda s: s.shift(1).rolling(11, min_periods=11).sum()))

# ------------------------------------------------------------------ 3. point-in-time merge
Q = Q.sort_values('av')
M = M.sort_values('T')
Qm = Q.drop(columns=['y', 'qq']).rename(columns={'q': 'fq'})
X = pd.merge_asof(M, Qm, left_on='T', right_on='av', by='k', direction='backward')
X['age_m'] = (X['T'].dt.year*12 + X['T'].dt.month) - ((X.fq//10)*12 + (X.fq % 10)*3)
X = X[(X.age_m <= 12) & X.ta.notna() & X.me.notna() & (X.n1 > 0)].copy()

me4 = X.me/1e4                      # TL -> panel units (1e4 TL)
X['ME4'] = me4
X['Z'] = (1.2*X.WCz + 1.4*X.re + 3.3*X.eb + 0.6*me4 + X.sat)/X.ta
adj = X.ta + 0.1*(me4 - X.oz)
lt = X.ta - X.te
O = (-1.32 - 0.407*np.log(pos(adj)) + 6.03*X.fb0/pos(adj) - 1.43*(X.ac - X.lc)/pos(adj) + 0.076*X.lc/pos(X.ac)
     - 1.72*(lt > X.ta).astype(float) - 2.37*X.nk/X.ta - 1.83*X.pt/pos(lt)
     + 0.285*(np.maximum(X.nu, X.nul) < 0).astype(float)
     - 0.521*(X.nu - X.nul)/(X.nu.abs() + X.nul.abs()).replace(0, np.nan))
X['O'] = -O
X['BM'] = X.oz/me4
X['PB'] = me4/pos(X.oz)

# ------------------------------------------------------------------ 4. monthly rank z-scores
PV = ['GPOA', 'ROE', 'ROA', 'CFOA', 'GMAR', 'ACC']
SV = ['BAB', 'LEV', 'O', 'Z', 'EVOL']
def z(s):
    r = s.rank(); return (r - r.mean())/r.std()
def comp(d, cols):
    return z(pd.concat([z(d[c]) for c in cols], axis=1).mean(axis=1, skipna=True))
def score(d, strict=False):
    d = d.copy()
    for c in PV+GV+SV: d[c] = d[c].replace([np.inf, -np.inf], np.nan)
    if strict: d.loc[d.gL < 3, GV] = np.nan
    d['Prof'] = comp(d, PV); d['Growth'] = comp(d, GV); d['Safety'] = comp(d, SV)
    ok = d.Prof.notna() & d.Safety.notna() & d.Growth.notna()
    d['Quality'] = np.nan
    d.loc[ok, 'Quality'] = z(d.loc[ok, ['Prof', 'Growth', 'Safety']].mean(axis=1))
    return d
SEC = pd.read_csv(B+'univ.csv').set_index('k').s
def sector_adjust(d):
    d = d.copy(); d['sec'] = d.k.map(SEC)
    big = d.groupby('sec').k.transform('size') >= 5
    for c in PV+GV+SV:
        v = d[c].replace([np.inf, -np.inf], np.nan)
        d[c] = np.where(big, v - v.groupby(d.sec).transform('median'), v)
    return d
out = []
for ym, d in X.groupby('ym'):
    if ym < 200912 or ym > 202609: continue
    a = score(d); b = score(d, strict=True); sn = score(sector_adjust(d))
    a['Quality_s'] = b.Quality; a['Growth_s'] = b.Growth
    for c in ['Quality', 'Prof', 'Growth', 'Safety']: a[c+'_sn'] = sn[c]
    out.append(a)
S = pd.concat(out)
keep = ['k', 'ym', 'fq', 'age_m', 'me', 'ret', 'ret1', 'mom', 'BM', 'PB', 'beta', 'gL'] + PV + GV + SV + \
       ['Prof', 'Growth', 'Safety', 'Quality', 'Quality_s', 'Growth_s', 'flag', 'Quality_sn', 'Prof_sn', 'Growth_sn', 'Safety_sn']
S[keep].to_csv(B+'scores_m.csv', index=False)
c = S.groupby('ym').agg(n=('k', 'size'), nQ=('Quality', 'count'), nQs=('Quality_s', 'count'), L=('gL', 'median'), nb=('beta', 'count'), nev=('EVOL', 'count'))
print(c.iloc[::6].to_string())
