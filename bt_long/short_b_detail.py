from bt import *
exec(open('short_bist50.py').read().split("F0 = pd.read_csv")[0].split("from bt import *")[1])
R = pd.read_csv(B+'short_bist50.csv', index_col=0); ex = R.MKT-R.RF
y = R.H-R.LB
# hangi hisseler en sık kısa bacakta
D = S[S.ym >= 201106]; cnt = {}; contrib = {}
for ym, d in D.groupby('ym'):
    x = d[d.Quality.notna()]; q30 = x.Quality.quantile(0.3); m = x[x.k.isin(b50(ym)) & (x.Quality <= q30)]
    if nxt(ym) not in R.index or m.empty: continue
    w = m.me/m.me.sum()
    for k, wi, r in zip(m.k, w, m.ret1):
        cnt[k] = cnt.get(k, 0)+1; contrib[k] = contrib.get(k, 0) - 0.5*wi*r   # kısa bacak QMJ'ye katkı (yarım ağırlık değil, tam: H - LB)
C2 = pd.DataFrame({'ay': cnt, 'katki_toplam_%': {k: -v*2*100*-1 for k, v in contrib.items()}}).sort_values('ay', ascending=False)
print('En sık kısa bacağa giren hisseler (ay sayısı, kısa bacak katkısı toplamı %):'); print(C2.head(15).round(1).to_string())
print('\nKısa bacak hisse sayısı dağılımı:', R.nB.describe()[['min','25%','50%','75%','max']].to_dict())
def a3(G):
    e = G.MKT-G.RF; yy = G.H-G.LB; a = ols(yy, [e, G.SMB, G.HML]); an = ols(yy, [e, G.SMB, G.HML], nw=6)
    return round(yy.mean()*100, 2), round(a[0][0]*100, 2), round(a[1][0], 2), round(an[1][0], 2), len(G)
for nm, lo, hi in [('tümü', 201107, 202609), ('2011-2018/06', 201107, 201806), ('2018/07-2026', 201807, 202609), ('2011-2024', 201107, 202412)]:
    print(nm, 'ort, 3F alfa, t, t(NW6), n:', a3(R.loc[lo:hi]))
# yasak dönemlerinde kısa bacak yok (sadece kaliteliler, nakit ağırlık yarım değil: H - RF)
ban = [(202003, 202006), (202302, 202412), (202504, 202508)]   # getiri ayları; 2020/06 sonrası BIST30, 2021/02 sonrası BIST50 serbest
inban = pd.Series(False, index=R.index)
for a, b in ban: inban |= (R.index >= a) & (R.index <= b)
yb = y.where(~inban, R.H-R.RF - (R.MKT-R.RF)*0)   # yasakta: yalnız kaliteliler (uzun)
yb2 = y.where(~inban, 0.0)                         # yasakta: pozisyon yok (nakit, fazla getiri 0)
for nm, yy in [('B, yasak aylarında pozisyon kapalı', yb2)]:
    a = ols(yy, [ex, R.SMB, R.HML]); print(nm, 'ort', round(yy.mean()*100, 2), '3F', round(a[0][0]*100, 2), 't', round(a[1][0], 2), 'kümülatif', round(((1+yy).prod()-1)*100, 1), '| yasak ay sayısı', int(inban.sum()))
cum = (1+y).cumprod(); dd = (cum/cum.cummax()-1).min()*100
cq = (1+(R.H-R.L)).cumprod(); ddq = (cq/cq.cummax()-1).min()*100
print('Max düşüş: B', round(dd, 1), '| ana QMJ', round(ddq, 1), '| oynaklık yıllık: B', round(y.std()*np.sqrt(12)*100, 1), 'QMJ', round((R.H-R.L).std()*np.sqrt(12)*100, 1))
print('Korelasyon B ile ana QMJ', round(y.corr(R.H-R.L), 2))
w = R.MKT.nsmallest(10).index; print('En kötü 10 ay B:', (y[w]*100).round(1).to_dict(), 'pozitif', int((y[w] > 0).sum()))
