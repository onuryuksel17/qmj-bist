"""QMJ BIST - portfolio tests (AFP Tables 3-5, 7-10 analogues)."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd, numpy as np, json, warnings
warnings.filterwarnings('ignore')
B = QMJ_ROOT + 'bt_long/'
S = pd.read_csv(B+'scores_m.csv')
fx = pd.read_csv(B+'fx_monthly.csv').set_index('ym')
mk = pd.read_csv(B+'mkt_xu100.csv').set_index('ym')
u = pd.read_csv(B+'univ.csv').set_index('k')
S['sec'] = S.k.map(u.s)

def nxt(ym): y, m = divmod(ym, 100); return y*100+m+1 if m < 12 else (y+1)*100+1
S['rym'] = S.ym.map(nxt)                          # return month
S = S[S.ret1.notna() & S.me.notna()]
S = S[S.rym <= 202609]                           # last complete month
# USD return
f0 = S.ym.map(fx.usdtry); f1 = S.rym.map(fx.usdtry)
S['ret1u'] = (1+S.ret1)*f0/f1 - 1

def ols(y, X, nw=0):
    X = np.column_stack([np.ones(len(y))] + [np.asarray(x) for x in X]); y = np.asarray(y)
    ok = ~np.isnan(y) & ~np.isnan(X).any(axis=1); X, y = X[ok], y[ok]
    b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y - X@b; n, k = X.shape
    XtXi = np.linalg.inv(X.T@X)
    if nw == 0:
        V = XtXi*(e@e)/(n-k)
    else:
        Sx = (X*e[:, None]).T@(X*e[:, None])
        for l in range(1, nw+1):
            w = 1 - l/(nw+1); G = (X[l:]*e[l:, None]).T@(X[:-l]*e[:-l, None]); Sx += w*(G+G.T)
        V = XtXi@Sx@XtXi*n/(n-k)
    t = b/np.sqrt(np.diag(V)); r2 = 1 - (e@e)/((y-y.mean())@(y-y.mean()))
    return b, t, r2, n

def wavg(d, r, w):
    x = d[[r, w]].dropna()
    return np.average(x[r], weights=x[w]) if len(x) else np.nan

def build_factors(Q='Quality', start=201806, ccy=''):
    R = 'ret1'+ccy
    D = S[(S.ym >= start)]
    out = {}
    for ym, d in D.groupby('ym'):
        r = {}
        r['MKT'] = wavg(d, R, 'me')
        r['MKT_EW'] = d[R].mean()
        big = d.me >= d.me.quantile(0.8)          # AFP international: 80th pct size breakpoint
        bigm = d.me >= d.me.median()
        def two3(var, bigmask, lo=0.3, hi=0.7):
            x = d[d[var].notna()]; bm = bigmask[x.index]
            q30, q70 = x[var].quantile(lo), x[var].quantile(hi)
            res = {}
            for sz, m in (('S', ~bm), ('B', bm)):
                xs = x[m]
                res[sz+'H'] = wavg(xs[xs[var] >= q70], R, 'me'); res[sz+'L'] = wavg(xs[xs[var] <= q30], R, 'me')
                res[sz+'M'] = wavg(xs[(xs[var] > q30) & (xs[var] < q70)], R, 'me')
            return res
        for nm, var in (('QMJ', Q), ('PMJ', 'Prof'), ('GMJ', 'Growth' if Q == 'Quality' else 'Growth_s'), ('SMJ', 'Safety')):
            p = two3(var, big)
            r[nm] = 0.5*(p['SH']+p['BH']) - 0.5*(p['SL']+p['BL'])
            if nm == 'QMJ':
                r['QMJ_S'] = p['SH']-p['SL']; r['QMJ_B'] = p['BH']-p['BL']
                pm = two3(var, bigm); r['QMJ_med'] = 0.5*(pm['SH']+pm['BH']) - 0.5*(pm['SL']+pm['BL'])
        p = two3('BM', big); r['HML'] = 0.5*(p['SH']+p['BH']) - 0.5*(p['SL']+p['BL'])
        r['SMB'] = np.nanmean([p['SH'], p['SM'], p['SL']]) - np.nanmean([p['BH'], p['BM'], p['BL']])
        p = two3('mom', big); r['UMD'] = 0.5*(p['SH']+p['BH']) - 0.5*(p['SL']+p['BL'])
        # deciles
        x = d[d[Q].notna()]
        dec = pd.qcut(x[Q].rank(method='first'), 10, labels=False)+1
        for i in range(1, 11):
            xi = x[dec == i]; r[f'D{i}'] = wavg(xi, R, 'me'); r[f'E{i}'] = xi[R].mean()
        r['n'] = len(x)
        out[nxt(ym)] = r
    F = pd.DataFrame(out).T
    rf = fx.rf_usd_m if ccy == 'u' else fx.rf_m
    prv = lambda ym: ym-1 if ym % 100 > 1 else ym-89
    F['RF'] = [rf.get(prv(int(i))) for i in F.index]      # rate known at formation month t, earned over t+1
    return F

def summarize(F, label):
    ex = lambda c: F[c] - F.RF
    MKT = ex('MKT')
    rows = []
    def line(name, y):
        y = y.astype(float)
        m = y.mean()*100; t = y.mean()/y.std()*np.sqrt(y.count()); sr = y.mean()/y.std()*np.sqrt(12)
        a1 = ols(y, [MKT]); a3 = ols(y, [MKT, F.SMB, F.HML]); a4 = ols(y, [MKT, F.SMB, F.HML, F.UMD])
        rows.append(dict(port=name, ret=m, t=t, SR=sr, a_capm=a1[0][0]*100, t_capm=a1[1][0], beta=a1[0][1],
                         a_3f=a3[0][0]*100, t_3f=a3[1][0], a_4f=a4[0][0]*100, t_4f=a4[1][0], n=y.count()))
    for i in range(1, 11): line(f'D{i}', ex(f'D{i}'))
    line('H-L', F.D10-F.D1)
    for i in range(1, 11): line(f'E{i}', ex(f'E{i}'))
    line('H-L EW', F.E10-F.E1)
    for c in ['QMJ', 'QMJ_S', 'QMJ_B', 'QMJ_med', 'PMJ', 'GMJ', 'SMJ', 'HML', 'SMB', 'UMD']: line(c, F[c])
    line('MKT', MKT)
    T = pd.DataFrame(rows).set_index('port')
    T.to_csv(B+f'res_{label}.csv')
    return T

if __name__ == "__main__":
    pd.set_option('display.width', 250)
    res = {}
    for label, Q, start, ccy in [('main_TL', 'Quality', 201106, ''), ('main_USD', 'Quality', 201106, 'u'), ('s2010_TL', 'Quality', 201012, ''), ('s2010_USD', 'Quality', 201012, 'u'),
                                 ('strict_TL', 'Quality_s', 201206, ''), ('strict_USD', 'Quality_s', 201206, 'u'),
                                 ('s2014_TL', 'Quality', 201312, ''), ('s2014_USD', 'Quality', 201312, 'u'),
                                 ('s2018_TL', 'Quality', 201806, ''), ('s2018_USD', 'Quality', 201806, 'u')]:
        F = build_factors(Q, start, ccy); F.to_csv(B+f'fac_{label}.csv')
        T = summarize(F, label)
        print('=====', label, F.index.min(), F.index.max(), len(F))
        print(T.round(2).to_string())
