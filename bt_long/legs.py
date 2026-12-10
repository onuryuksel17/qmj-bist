"""QMJ getirisinin uzun (kaliteli) ve kısa (çöp) bacaklara ayrıştırılması."""
from bt import *
F0 = pd.read_csv(B+'fac_main_TL.csv', index_col=0)
D = S[S.ym >= 201106]; out = {}
for ym, d in D.groupby('ym'):
    x = d[d.Quality.notna()]; big = x.me >= d.me.quantile(0.8)
    q30, q70 = x.Quality.quantile(0.3), x.Quality.quantile(0.7); r = {}
    for sz, m in (('S', ~big), ('B', big)):
        xs = x[m]
        r[sz+'H'] = wavg(xs[xs.Quality >= q70], 'ret1', 'me'); r[sz+'L'] = wavg(xs[xs.Quality <= q30], 'ret1', 'me')
        r[sz+'A'] = wavg(xs, 'ret1', 'me')
    out[nxt(ym)] = r
L = pd.DataFrame(out).T.loc[F0.index]
L['H'] = 0.5*(L.SH+L.BH); L['Lo'] = 0.5*(L.SL+L.BL); L['A'] = 0.5*(L.SA+L.BA)     # A: aynı büyüklük karışımında tüm hisseler
L['QMJ'] = L.H-L.Lo
assert np.allclose(L.QMJ, F0.QMJ, atol=1e-9)
L['uzun'] = L.H-L.A; L['kisa'] = L.A-L.Lo
for c in ['MKT','SMB','HML','UMD','RF']: L[c] = F0[c]
ex = L.MKT-L.RF
def st(y):
    a = ols(y, [ex, L.SMB, L.HML]); return y.mean()*100, y.mean()/y.std()*np.sqrt(len(y)), a[0][0]*100, a[1][0]
rows = {}
for nm, y in [('Kaliteli bacak (H−RF)', L.H-L.RF), ('Çöp bacak (Lo−RF)', L.Lo-L.RF), ('Kıyas: tüm hisseler aynı büyüklük karışımı (A−RF)', L.A-L.RF),
              ('Uzun katkı (H−A)', L.uzun), ('Kısa katkı (A−Lo)', L.kisa), ('QMJ', L.QMJ),
              ('QMJ_S uzun (SH−SA)', L.SH-L.SA), ('QMJ_S kısa (SA−SL)', L.SA-L.SL), ('QMJ_B uzun (BH−BA)', L.BH-L.BA), ('QMJ_B kısa (BA−BL)', L.BA-L.BL)]:
    rows[nm] = st(y)
T = pd.DataFrame(rows, index=['ort %/ay','t','3F alfa','t alfa']).T
pd.set_option('display.width', 200); print(T.round(2).to_string())
print('\nPay (ortalama getiri): uzun %.0f%%, kısa %.0f%%' % (100*L.uzun.mean()/L.QMJ.mean(), 100*L.kisa.mean()/L.QMJ.mean()))
aH = ols(L.H-L.RF, [ex, L.SMB, L.HML])[0][0]; aL = ols(L.Lo-L.RF, [ex, L.SMB, L.HML])[0][0]
print('Pay (3F alfa): uzun alfa %.2f, kısa alfa %.2f (QMJ alfa %.2f) -> uzun %.0f%%, kısa %.0f%%' % (aH*100, -aL*100, (aH-aL)*100, 100*aH/(aH-aL), 100*-aL/(aH-aL)))
qn = pd.qcut(L.MKT, 5, labels=['1 en kötü','2','3','4','5 en iyi'])
print('\nPiyasa beşlilerine göre (%/ay):'); print((L.groupby(qn)[['uzun','kisa','QMJ','MKT']].mean()*100).round(2).to_string())
print('\nYıllara göre katkı (%):')
yr = L.index//100
print(pd.DataFrame({c: L.groupby(yr)[c].apply(lambda s: ((1+s).prod()-1)*100) for c in ['uzun','kisa','QMJ']}).round(1).T.to_string())
cum = lambda s: ((1+s).prod()-1)*100
print('\nKümülatif: uzun %.0f%%, kısa %.0f%%, QMJ %.0f%%' % (cum(L.uzun), cum(L.kisa), cum(L.QMJ)))
for nm, a, b in [('Eylül 2026', 202609, 202609), ('Covid düşüş', 202002, 202003), ('Covid toparlanma', 202004, 202006), ('2019-20 ralli', 201906, 202001), ('2022', 202201, 202212), ('2018 kur şoku', 201807, 201810)]:
    s = L.loc[a:b]; print(nm, {c: round(cum(s[c]), 1) for c in ['uzun','kisa','QMJ']})
L.to_csv(B+'legs_main_TL.csv')
