"""Kısa bacağı BIST 50 üyeleriyle sınırlayan QMJ versiyonları (2011-07 .. 2026-09)."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
from bt import *
C = pd.read_parquet(QMJ_ROOT + 'gh/bist-constituents/data/bist_constituents.parquet')
C = C[C['index'].notna()]; C['snapshot_date'] = pd.to_datetime(C.snapshot_date)
snaps = sorted(C.snapshot_date.unique())
mem = {s: set(C[(C.snapshot_date == s) & C['index'].isin(['XU030', 'XU050'])].ticker) for s in snaps}
def b50(ym):  # formasyon ayı sonunda geçerli son endeks dönemi
    end = pd.Timestamp(year=ym//100, month=ym % 100, day=1) + pd.offsets.MonthEnd(0)
    s = [x for x in snaps if x <= end][-1]; return mem[s]
F0 = pd.read_csv(B+'fac_main_TL.csv', index_col=0)
D = S[S.ym >= 201106]; out = {}
for ym, d in D.groupby('ym'):
    x = d[d.Quality.notna()].copy(); big = x.me >= d.me.quantile(0.8)
    q30, q70 = x.Quality.quantile(0.3), x.Quality.quantile(0.7)
    H = 0.5*(wavg(x[~big & (x.Quality >= q70)], 'ret1', 'me') + wavg(x[big & (x.Quality >= q70)], 'ret1', 'me'))
    L = 0.5*(wavg(x[~big & (x.Quality <= q30)], 'ret1', 'me') + wavg(x[big & (x.Quality <= q30)], 'ret1', 'me'))
    m = x[x.k.isin(b50(ym))]
    # A: BIST 50 üyeleri içinde en düşük kaliteli %30 (kendi içinde sıralama)
    mq = m.Quality.quantile(0.3); LA = m[m.Quality <= mq]
    # B: tüm piyasaya göre çöp dilimine (alt %30) düşen BIST 50 üyeleri
    LB = m[m.Quality <= q30]
    out[nxt(ym)] = dict(H=H, L=L, LA=wavg(LA, 'ret1', 'me'), LA_ew=LA.ret1.mean(), LB=wavg(LB, 'ret1', 'me'),
                        B50=wavg(m, 'ret1', 'me'), nA=len(LA), nB=len(LB), n50=len(m))
R = pd.DataFrame(out).T.loc[F0.index]
assert np.allclose(R.H - R.L, F0.QMJ)
R['LB'] = R.LB.fillna(R.B50)   # B'de çöp üye yoksa o ay kısa bacak = BIST 50 (piyasa hedge'i)
for c in ['MKT', 'SMB', 'HML', 'UMD', 'RF']: R[c] = F0[c]
ex = R.MKT - R.RF
def st(y, nm):
    a1 = ols(y, [ex]); a3 = ols(y, [ex, R.SMB, R.HML]); a4 = ols(y, [ex, R.SMB, R.HML, R.UMD])
    cum = ((1+y).prod()-1)*100
    return dict(port=nm, ort=y.mean()*100, t=y.mean()/y.std()*np.sqrt(len(y)), capm=a1[0][0]*100, t_capm=a1[1][0], beta=a1[0][1],
                a3=a3[0][0]*100, t3=a3[1][0], a4=a4[0][0]*100, t4=a4[1][0], kum=cum)
rows = [st(R.H-R.L, 'QMJ (ana: kısa bacak tüm çöpler)'),
        st(R.H-R.LA, 'A: kaliteliler − BIST 50 içindeki en çöp %30'),
        st(R.H-R.LB, 'B: kaliteliler − çöp dilimindeki BIST 50 üyeleri'),
        st(R.H-R.B50, 'C: kaliteliler − BIST 50 (endeks hedge)'),
        st(R.H-R.RF, 'D: yalnız kaliteliler (açığa satış yok)')]
T = pd.DataFrame(rows).set_index('port'); pd.set_option('display.width', 250)
print(T.round(2).to_string())
print('\nBIST 50 finans dışı üye sayısı ort.', R.n50.mean().round(1), '| A kısa bacak ort. hisse', R.nA.mean().round(1), '| B kısa bacak ort. hisse', R.nB.mean().round(1), ', B boş ay', int((R.nB == 0).sum()))
qn = pd.qcut(R.MKT, 5, labels=False)
print('\nPiyasanın en kötü %20 aylarında (%/ay):', {k: round(v, 2) for k, v in {'QMJ': (R.H-R.L)[qn == 0].mean()*100, 'A': (R.H-R.LA)[qn == 0].mean()*100, 'B': (R.H-R.LB)[qn == 0].mean()*100, 'C': (R.H-R.B50)[qn == 0].mean()*100, 'MKT': R.MKT[qn == 0].mean()*100}.items()})
for hi in [202412]:
    G = R.loc[:hi]; e = G.MKT-G.RF
    for nm, y in [('QMJ', G.H-G.L), ('A', G.H-G.LA), ('B', G.H-G.LB), ('C', G.H-G.B50)]:
        a = ols(y, [e, G.SMB, G.HML]); print('2011-2024', nm, '3F', round(a[0][0]*100, 2), 't', round(a[1][0], 2))
yr = R.index//100
print(pd.DataFrame({nm: (y).groupby(yr).apply(lambda s: ((1+s).prod()-1)*100) for nm, y in [('QMJ', R.H-R.L), ('A', R.H-R.LA), ('C', R.H-R.B50)]}).round(1).T.to_string())
R.to_csv(B+'short_bist50.csv')
