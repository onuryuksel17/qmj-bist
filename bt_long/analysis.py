"""Crisis behaviour, price of quality, persistence, decile characteristics."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd, numpy as np, json, warnings
warnings.filterwarnings('ignore')
B = QMJ_ROOT + 'bt_long/'
from bt import ols, S as SR
S = pd.read_csv(B+'scores_m.csv')
u = pd.read_csv(B+'univ.csv').set_index('k'); S['sec'] = S.k.map(u.s)
F = pd.read_csv(B+'fac_main_TL.csv', index_col=0)
mk = pd.read_csv(B+'mkt_xu100.csv').set_index('ym'); mk['r'] = mk.close.pct_change()
F['XU100'] = mk.r.reindex(F.index).values
out = {}
ex = F.MKT.rename('mkt_raw')   # nominal VW market return: TL rf swings 0.7-4%/month, so crisis months are classified on the raw return

# ---------------- 1. crisis / bear months
q = pd.qcut(ex, 5, labels=['1 (en kötü)', '2', '3', '4', '5 (en iyi)'])
t1 = F.groupby(q)[['QMJ', 'QMJ_S', 'QMJ_B']].mean()*100
t1['MKT'] = ex.groupby(q).mean()*100; t1['n'] = q.value_counts()
print('QMJ by market-return quintile (%/month)\n', t1.round(2))
dn = (ex < 0).astype(float)
b = ols(F.QMJ, [ex*dn, ex*(1-dn)])
print('QMJ = a + b- MKT- + b+ MKT+ :', np.round(b[0], 3), np.round(b[1], 2))
worst = ex.nsmallest(10)
w = pd.DataFrame({'MKT': worst*100, 'QMJ': F.QMJ[worst.index]*100, 'H-L': (F.D10-F.D1)[worst.index]*100, 'XU100': F.XU100[worst.index]*100})
print('10 worst market months\n', w.round(1)); print('avg', w.mean().round(2).to_dict(), 'QMJ>0 in', int((w.QMJ>0).sum()), 'of 10')
out['worst10'] = dict(mkt=float(w.MKT.mean()), qmj=float(w.QMJ.mean()), pos=int((w.QMJ>0).sum()))
ep = {'2011 Ağustos (Avrupa borç krizi)': (201108, 201108), '2013 Mayıs–Haziran (Fed/Gezi)': (201305, 201306),
      '2016 Temmuz (darbe girişimi)': (201607, 201607), '2018 kur şoku (Tem–Eki 2018)': (201807, 201810), 'Covid (Şub–Mar 2020)': (202002, 202003),
      'Eylül 2026 düşüşü': (202609, 202609), '2021 Kasım–Aralık kur krizi': (202111, 202112),
      '2022 yükseliş': (202201, 202212), '2023 seçim dönemi (Mar–Haz)': (202303, 202306)}
er = {}
for k, (a, z) in ep.items():
    m = (F.index >= a) & (F.index <= z)
    er[k] = dict(ay=int(m.sum()), MKT=round(((1+ex[m]).prod()-1)*100, 1), QMJ=round(((1+F.QMJ[m]).prod()-1)*100, 1),
                 HL=round(((1+(F.D10-F.D1)[m]).prod()-1)*100, 1))
print(pd.DataFrame(er).T)
out['quint'] = t1.round(3).reset_index().astype(str).values.tolist(); out['episodes'] = er; out['updown'] = [float(x) for x in b[0]] + [float(x) for x in b[1]]

# ---------------- 2. price of quality (Fama-MacBeth)
def z(s):
    r = s.rank(); return (r-r.mean())/r.std()
rows = []
for ym, d in S[(S.ym >= 201106) & (S.ym <= 202608)].groupby('ym'):
    d = d[(d.PB > 0) & d.Quality.notna()].copy()
    if len(d) < 50: continue
    y = z(np.log(d.PB))
    r1 = ols(y, [d.Quality])
    r2 = ols(y, [d.Quality, np.log(d.me)])
    secd = pd.get_dummies(d.sec, drop_first=True).astype(float)
    r3 = ols(y, [d.Quality, np.log(d.me)] + [secd[c] for c in secd.columns])
    rc = ols(y, [d.Prof, d.Growth, d.Safety, np.log(d.me)])
    rows.append(dict(ym=ym, b1=r1[0][1], R1=r1[2], b2=r2[0][1], R2=r2[2], b3=r3[0][1], R3=r3[2],
                     bP=rc[0][1], bG=rc[0][2], bS=rc[0][3], Rc=rc[2], n=len(d)))
P = pd.DataFrame(rows).set_index('ym'); P.to_csv(B+'price_of_quality.csv')
fm = lambda s: (s.mean(), s.mean()/s.std()*np.sqrt(len(s)))
print('Price of quality (Fama-MacBeth):')
for c in ['b1', 'b2', 'b3', 'bP', 'bG', 'bS']:
    m, t = fm(P[c]); print(f'  {c}: {m:.3f} (t={t:.1f})')
print('  avg R2:', P[['R1', 'R2', 'R3', 'Rc']].mean().round(3).to_dict(), ' share of months b1>0:', round((P.b1 > 0).mean(), 2))
# does the price of quality predict future QMJ? (next 12m avg QMJ on b at t)
Fq = F.QMJ.copy(); Fq.index = Fq.index.astype(int)
def prev(ym): return ym-1 if ym % 100 > 1 else ym-89
fut = {}
idx = list(Fq.index)
for ym in P.index:
    r = nxt = None
    first = (ym+1) if ym % 100 < 12 else (ym//100+1)*100+1
    if first in idx:
        i = idx.index(first); seg = Fq.iloc[i:i+12]
        if len(seg) == 12: fut[ym] = seg.mean()
fut = pd.Series(fut)
pp = P.b2.reindex(fut.index)
rp = ols(fut*100, [pp], nw=12)
print('Future 12m QMJ (%/mo) on price of quality b2: slope', np.round(rp[0], 2), 't(NW12)', np.round(rp[1], 2), 'n', rp[3])
out['poq'] = {c: [float(x) for x in fm(P[c])] for c in ['b1', 'b2', 'b3', 'bP', 'bG', 'bS']}
out['poq_R2'] = P[['R1', 'R2', 'R3']].mean().round(3).to_dict(); out['poq_pred'] = [float(rp[0][1]), float(rp[1][1]), int(rp[3])]

# ---------------- 3. persistence
X = S[S.Quality.notna()][['k', 'ym', 'Quality', 'Prof', 'Growth', 'Safety']].copy()
X['mi'] = (X.ym//100)*12 + X.ym % 100
X['dec'] = X.groupby('ym').Quality.transform(lambda s: pd.qcut(s.rank(method='first'), 10, labels=False)+1)
res = {}
for h in (0, 12, 36, 60):
    Y = X[['k', 'mi', 'Quality']].copy(); Y['mi'] -= h
    j = X[['k', 'mi', 'dec']].merge(Y, on=['k', 'mi'], suffixes=('', '_h'))
    res[h] = j.groupby('dec').Quality.mean()
    res[f'n{h}'] = j.groupby('dec').size()
Pz = pd.DataFrame({f't+{h}': res[h] for h in (0, 12, 36, 60)}).round(2)
Pz['N(t+60)'] = res['n60']
print('Persistence: mean Quality z by decile at t\n', Pz)
Pz.to_csv(B+'persistence.csv')
# rank correlation of quality t vs t+12/36/60
for h in (12, 36, 60):
    Y = X[['k', 'mi', 'Quality']].copy(); Y['mi'] -= h
    j = X[['k', 'mi', 'Quality']].merge(Y, on=['k', 'mi'], suffixes=('', '_h'))
    print(f'  avg cross-sectional rank corr t vs t+{h}:', round(j.groupby('mi').apply(lambda d: d.Quality.corr(d.Quality_h, method='spearman')).mean(), 3))

# ---------------- 4. decile characteristics (main sample)
D = S[(S.ym >= 201106) & (S.ym <= 202608) & S.Quality.notna()].copy()
D['dec'] = D.groupby('ym').Quality.transform(lambda s: pd.qcut(s.rank(method='first'), 10, labels=False)+1)
ch = D.groupby('dec').agg(Quality=('Quality', 'mean'), Prof=('Prof', 'mean'), Growth=('Growth', 'mean'), Safety=('Safety', 'mean'),
                          PB=('PB', 'median'), beta=('beta', 'mean'), ME_mn=('me', lambda s: s.median()/1e6), n=('k', 'size'))
ch['n'] = (ch.n/D.ym.nunique()).round(0)
print('Decile characteristics\n', ch.round(2))
ch.to_csv(B+'decile_chars.csv')
json.dump(out, open(B+'analysis_out.json', 'w'), ensure_ascii=False, indent=1, default=str)
