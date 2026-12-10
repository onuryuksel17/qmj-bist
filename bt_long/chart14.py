import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
exec(open('charts.py').read().split('# 1 cumulative')[0])
S2=pd.read_csv(B+'scores_m.csv'); m=S2.ym.max(); x=S2[(S2.ym==m)&S2.Quality.notna()].copy()
C=pd.read_parquet(QMJ_ROOT + 'gh/bist-constituents/data/bist_constituents.parquet'); C=C[C['index'].notna()]
last=C.snapshot_date.max(); b100=set(C[C.snapshot_date==last].ticker)
y=x.sort_values('Quality',ascending=False)
top=y.head(10); bot=y.tail(10).iloc[::-1]
fig=plt.figure(figsize=(W,H),dpi=DPI)
header(fig,"Tüm BIST'te kalite notu",
       f"Finans dışı {len(x)} şirket. Eylül 2026 sonu itibarıyla açıklanmış bilançolar. Not: 16 ölçünün standartlaştırılmış ortalaması (z)",
       src="Kaynak: KAP, Borsa İstanbul, Fintables. AFP (2019) tanımları, hesaplama @restinmarket. Yatırım tavsiyesi değildir; tek tek şirket notları veri hatasına açıktır.")
def table(rows,x0,title,col):
    fig.text(x0,0.775,title,fontsize=19,fontweight='bold',color=col)
    fig.text(x0+0.225,0.725,"Not",fontsize=12.5,color=INK2,ha='right')
    fig.text(x0+0.165,0.725,"Piyasa değeri",fontsize=12,color=INK2,ha='right')
    for j,lab in enumerate(["Kârlılık","Büyüme","Güvenlik"]): fig.text(x0+0.28+j*0.058,0.725,lab,fontsize=12,color=INK2,ha='center')
    for i,r in enumerate(rows.itertuples()):
        yy=0.67-i*0.053
        fig.text(x0,yy,f"{i+1}.",fontsize=14,color=INK2,va='center')
        fig.text(x0+0.025,yy,r.k,fontsize=15.5,fontweight='bold',color=INK,va='center')
        fig.text(x0+0.165,yy,f"{tr(r.me/1e9,1)} MR TL",fontsize=12.5,color=INK2,va='center',ha='right')
        fig.text(x0+0.225,yy,tr(r.Quality,2),fontsize=15,fontweight='bold',color=col,va='center',ha='right')
        for j,v in enumerate([r.Prof,r.Growth,r.Safety]):
            cx=x0+0.28+j*0.058; w=0.024*max(min(v,1.8),-1.8)/1.8
            fig.patches.append(matplotlib.patches.Rectangle((cx,yy-0.011),w,0.022,transform=fig.transFigure,color=BLUE if v>0 else ORANGE,alpha=0.85))
            fig.lines.append(matplotlib.lines.Line2D([cx,cx],[yy-0.018,yy+0.018],transform=fig.transFigure,color=MUTED,lw=0.8))
table(top,0.06,"En yüksek 10",BLUE); table(bot,0.53,"En düşük 10",ORANGE)
fig.text(0.06,0.11,"Çubuklar: üç bileşenin her biri (sağa mavi = ortalamanın üstü, sola turuncu = altı). Aylık güncellenecek.",fontsize=12.5,color=INK2)
fig.savefig(OUT+'14_tum_bist_kalite_notu.png'); plt.close(fig)
print(top[['k','Quality']].round(2).to_string()); print(bot[['k','Quality']].round(2).to_string())
