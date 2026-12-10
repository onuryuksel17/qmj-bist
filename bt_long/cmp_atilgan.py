from bt import *
D = S[S.ym >= 201106].copy()
def q5(ccy, lo, hi, minme=None):
    R = 'ret1'+ccy; out = {}
    for ym, d in D.groupby('ym'):
        x = d[d.Quality.notna()]
        if minme is not None: x = x[x.me >= x.me.quantile(minme)]
        q = pd.qcut(x.Quality.rank(method='first'), 5, labels=False)
        out[nxt(ym)] = {f'Q{i+1}': wavg(x[q == i], R, 'me') for i in range(5)} | {'MKT': wavg(d, R, 'me')}
    F = pd.DataFrame(out).T.loc[lo:hi]
    rf = fx.rf_usd_m if ccy == 'u' else fx.rf_m
    prv = lambda ym: ym-1 if ym % 100 > 1 else ym-89
    F['RF'] = [rf.get(prv(int(i))) for i in F.index]
    y = F.Q5 - F.Q1; a = ols(y, [F.MKT - F.RF], nw=6)
    t = y.mean()/ (y.std()/np.sqrt(len(y)))
    return round(y.mean()*100, 2), round(t, 2), round(a[0][0]*100, 2), round(a[1][0], 2), len(y)
for lab, ccy, lo, hi, mm in [('TL 2011-26', '', 201107, 202609, None), ('USD 2011-26', 'u', 201107, 202609, None),
                             ('USD 2011-24', 'u', 201107, 202412, None), ('USD 2011-25 Ağu', 'u', 201107, 202508, None),
                             ('USD 2011-24, en küçük %50 hariç', 'u', 201107, 202412, 0.5)]:
    print(lab, q5(ccy, lo, hi, mm))
