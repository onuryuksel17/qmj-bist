exec(open('charts.py').read().split('# 1 cumulative')[0])
o=pd.read_csv(B+'out/kalite_notu_2026_09.csv'); b=o[o.buyukluk.str.startswith('büyük')]
K=b[b.dilim=='kaliteli']; J=b[b.dilim=='çöp']
fig=plt.figure(figsize=(W,H),dpi=DPI)
header(fig,"Büyük şirketlerde kaliteli ve çöp dilim",
       f"Piyasa değerine göre ilk %20'deki {len(b)} finans dışı şirket. Kalite notunda tüm BIST'in üst %30'u ve alt %30'u. Eylül 2026 sonu",
       src="Kaynak: KAP, Borsa İstanbul, Fintables. AFP (2019) tanımları, hesaplama @restinmarket. Tek tek şirket notları veri hatasına açıktır. Aylık güncellenecek.")
fig.text(0.06,0.775,f"Kaliteli dilim ({len(K)})",fontsize=20,fontweight='bold',color=BLUE)
fig.text(0.76,0.775,f"Çöp dilim ({len(J)})",fontsize=20,fontweight='bold',color=ORANGE)
nc=4
for i,r in enumerate(K.itertuples()):
    c,rw=i%nc,i//nc; x0=0.06+c*0.165; y0=0.715-rw*0.052
    fig.text(x0,y0,r.hisse,fontsize=15,fontweight='bold',color=INK,va='center')
    fig.text(x0+0.072,y0,f"{tr(r.kalite_notu,2)}",fontsize=12.5,color=BLUE,va='center')
for i,r in enumerate(J.sort_values('kalite_notu').itertuples()):
    y0=0.715-i*0.052
    fig.text(0.76,y0,r.hisse,fontsize=15,fontweight='bold',color=INK,va='center')
    fig.text(0.832,y0,f"{tr(r.kalite_notu,2)}",fontsize=12.5,color=ORANGE,va='center')
fig.lines.append(matplotlib.lines.Line2D([0.73,0.73],[0.15,0.79],transform=fig.transFigure,color=GRID,lw=1.2))
fig.text(0.76,0.30,"Büyük şirketlerin yarısı kaliteli\ndilimde, yalnızca 7'si çöp diliminde.\nÇöp hisselerin çoğu küçük ve orta boy.",fontsize=13,color=INK2,va='top',linespacing=1.5)
fig.text(0.06,0.10,"Sıralama kalite notuna göre (yüksekten düşüğe; çöpte en düşükten). Sayılar kalite notu (z).",fontsize=12.5,color=INK2)
fig.savefig(OUT+'15_buyukler_kalite.png'); plt.close(fig)
