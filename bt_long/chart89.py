import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
exec(open('charts.py').read().split('# 1 cumulative')[0])
from matplotlib.patches import FancyBboxPatch
# 8: kalite notu nasıl kuruldu
fig = plt.figure(figsize=(W,H), dpi=DPI)
header(fig, "Kalite notu 16 ölçüden oluşuyor", "Asness, Frazzini ve Pedersen (2019) tanımları. Her ölçü her ay şirketler arasında sıralanıp standartlaştırılıyor",
       src="Kaynak: AFP (2019) tanımları; hesaplama @restinmarket. KAP mali tabloları ve Borsa İstanbul fiyatları, Tem 2011–Eyl 2026.")
cols = [("Kârlılık", "6 ölçü", ["Brüt kâr / varlıklar", "Özkaynak kârlılığı (ROE)", "Aktif kârlılığı (ROA)", "Nakit akışı / varlıklar", "Brüt kâr marjı", "Kârın nakde dönüşü (düşük tahakkuk)"], BLUE),
        ("Büyüme", "5 ölçü", ["5 yılda brüt kâr / varlık artışı", "5 yılda ROE artışı", "5 yılda ROA artışı", "5 yılda nakit akışı artışı", "5 yılda brüt marj artışı"], "#5a9be6"),
        ("Güvenlik", "5 ölçü", ["Düşük beta", "Düşük borçluluk", "Düşük iflas riski (Ohlson O-skoru)", "Güçlü finansal yapı (Altman Z-skoru)", "İstikrarlı kâr (düşük ROE oynaklığı)"], "#1d5aa6")]
x0, w, gap, top = 0.05, 0.283, 0.0235, 0.76
for i, (t, n, items, c) in enumerate(cols):
    x = x0 + i*(w+gap)
    fig.patches.append(FancyBboxPatch((x, 0.25), w, top-0.25, boxstyle="round,pad=0,rounding_size=0.012", transform=fig.transFigure, facecolor="#ffffff", edgecolor=GRID, lw=1.2))
    fig.patches.append(FancyBboxPatch((x, top-0.085), w, 0.085, boxstyle="round,pad=0,rounding_size=0.012", transform=fig.transFigure, facecolor=c, edgecolor=c))
    fig.text(x+0.018, top-0.043, t, fontsize=22, fontweight="bold", color="white", va="center")
    fig.text(x+w-0.018, top-0.043, n, fontsize=14, color="white", va="center", ha="right")
    for j, it in enumerate(items):
        fig.text(x+0.018, top-0.125-j*0.064, "•  " + it, fontsize=14.5, color=INK, va="center")
fig.text(0.5, 0.175, "Üç skorun ortalaması = kalite notu   →   en üst %30 \"kaliteli\", en alt %30 \"çöp\"   →   her ay yeniden",
         fontsize=17, fontweight="bold", ha="center", color=INK)
fig.text(0.5, 0.125, "Yalnızca o tarihe kadar KAP'ta açıklanmış bilançolar kullanılır. Finans şirketleri makaledeki gibi dışarıda.", fontsize=13, ha="center", color=INK2)
fig.savefig(OUT+'8_kalite_notu.png'); plt.close(fig)

# 9: hayatta kalma
S2 = pd.read_csv(B+'scores_m.csv', usecols=['k','ym','Quality']); S2 = S2[(S2.ym >= 201106) & S2.Quality.notna()]
dl = set(pd.read_csv(QMJ_ROOT + 'ext/dl_meta.csv').k)
S2['dl'] = S2.k.isin(dl)
g = S2.groupby([S2.ym//100, 'dl']).k.nunique().unstack().fillna(0).loc[2011:2020]
fig = plt.figure(figsize=(W,H), dpi=DPI)
header(fig, "Hazır veride görünmeyen şirketler",
       "Her yıl teste giren şirketler: bugün hâlâ borsada olanlar ve sonradan kottan çıkanlar")
ax = fig.add_axes([0.07,0.14,0.86,0.62]); clean(ax)
yrs = g.index.values
ax.bar(yrs, g[False], width=0.66, color=GRAYBAR, label="Bugün hâlâ borsada")
ax.bar(yrs, g[True], bottom=g[False], width=0.66, color=ORANGE, label="Sonradan kottan çıktı (hazır veride yok)")
for y in yrs:
    t = g.loc[y].sum(); p = g.loc[y, True]/t*100
    ax.text(y, t+4, f"%{tr(p,0)}", ha="center", fontsize=13.5, fontweight="bold", color=ORANGE if p >= 5 else INK2)
ax.set_xticks(yrs); ax.set_xticklabels([str(y) for y in yrs], fontsize=13)
ax.set_ylabel("Şirket sayısı", color=INK2); ax.set_ylim(0, g.sum(axis=1).max()*1.15)
ax.legend(frameon=False, loc="upper left", fontsize=13)
fig.text(0.07, 0.075, "Turuncu yüzde: o yıl testteki şirketlerden sonradan kottan çıkanların payı. Kottan çıkış verisi 2022 sonuna kadar.", fontsize=12.5, color=INK2)
fig.savefig(OUT+'9_hayatta_kalma.png'); plt.close(fig)
print(g.assign(p=(g[True]/g.sum(axis=1)*100).round(1)))
