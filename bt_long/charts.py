import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import matplotlib
matplotlib.use("Agg")
import matplotlib.ticker, json
import matplotlib.pyplot as plt, numpy as np, pandas as pd, os
SURF="#fcfcfb"; INK="#0b0b0b"; INK2="#52514e"; MUTED="#8a8984"; GRID="#e6e5e0"
BLUE="#2a78d6"; ORANGE="#eb6834"; GRAYBAR="#c9c7c0"; BLUEL="#a9c8ef"
plt.rcParams.update({"font.family":"Inter","font.size":13,"text.color":INK,"axes.edgecolor":GRID,
  "xtick.color":INK2,"ytick.color":INK2,"figure.facecolor":SURF,"axes.facecolor":SURF,"savefig.facecolor":SURF})
W,H,DPI=16,9,120
B=QMJ_ROOT + 'bt_long/'; OUT=B+'out/'; os.makedirs(OUT,exist_ok=True)
SRC="Kaynak: KAP, Borsa İstanbul bültenleri, İş Yatırım, Fintables, TCMB. Kottan çıkanlar dahil. AFP (2019) tanımları. Tem 2011–Eyl 2026, aylık."
def tr(x,d=1): return f"{x:,.{d}f}".replace(",","X").replace(".",",").replace("X",".").replace("-","−")
def pct(x,d=1,sign=False):
    x=round(x,d); s=("+" if sign and x>0 else ("−" if x<0 else "")); return f"{s}%{tr(abs(x),d)}"
def header(fig,title,sub,src=SRC):
    fig.text(0.05,0.93,title,fontsize=30,fontweight="bold",va="top")
    fig.text(0.05,0.855,sub,fontsize=16,color=INK2,va="top")
    fig.text(0.05,0.035,src,fontsize=11,color=MUTED)
    fig.text(0.95,0.035,"@restinmarket",fontsize=13,color=MUTED,ha="right",fontweight="bold")
def clean(ax):
    for s in ['top','right','left']: ax.spines[s].set_visible(False)
    ax.tick_params(length=0); ax.grid(axis='y',color=GRID,lw=1); ax.set_axisbelow(True)
F=pd.read_csv(B+'fac_main_TL.csv',index_col=0)
T=pd.read_csv(B+'res_main_TL.csv',index_col=0)
dt=pd.to_datetime([f"{i//100}-{i%100:02d}-15" for i in F.index])
mex=F.MKT  # nominal market return for crisis classification

# 1 cumulative
fig=plt.figure(figsize=(W,H),dpi=DPI)
q=(1+F.QMJ).cumprod(); hl=(1+(F.D10-F.D1)).cumprod()
header(fig,"Kaliteli hisseler çöpü geride bıraktı",
       f"QMJ: kaliteliyi al, çöpü açığa sat. Risksiz faizin üzerine kümülatif {pct((q.iloc[-1]-1)*100,0)} ek getiri (ayda ort. {pct(F.QMJ.mean()*100,2)})")
ax=fig.add_axes([0.06,0.13,0.80,0.66]); clean(ax)
ax.plot(dt,q,color=BLUE,lw=2.8)
ax.axhline(1,color=MUTED,lw=1)
ax.text(dt[-1],q.iloc[-1],f"  QMJ\n  {tr(q.iloc[-1],2)}",color=INK,fontsize=14,fontweight="bold",va="center")
for ym,lab in [(201108,"Ağustos 2011"),(201810,"2018 kur şoku"),(202003,"Covid"),(202609,"Eylül 2026")]:
    i=list(F.index).index(ym); ax.annotate(lab,(dt[i],q.iloc[i]),xytext=(0,38),textcoords='offset points',ha='center',fontsize=12,color=INK2,
        arrowprops=dict(arrowstyle='-',color=MUTED,lw=1))
i=list(F.index).index(202212); ax.annotate("2022 rallisi: çöp uçtu",(dt[i],q.iloc[i]),xytext=(-150,-30),textcoords='offset points',ha='center',fontsize=12,color=INK2,arrowprops=dict(arrowstyle='-',color=MUTED,lw=1))
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v,p: tr(v,2)))
ax.set_ylabel("1 TL'nin değeri (risksiz faiz üstü)",color=INK2); ax.set_ylim(0.6,2.5)
fig.savefig(OUT+'1_qmj_kumulatif.png'); plt.close(fig)

# 2 decile alphas (3F, metinle aynı model)
fig=plt.figure(figsize=(W,H),dpi=DPI)
a=T.loc[[f'D{i}' for i in range(1,11)],'a_3f']
header(fig,"Çöp hisseler riske göre geride kaldı",
       "Kalite skoruna göre 10 portföy. Piyasa, büyüklük ve ucuzluk etkileri arındırılmış aylık fazla getiri (Fama-French 3 faktör alfası)")
ax=fig.add_axes([0.06,0.16,0.88,0.62]); clean(ax)
cols=[ORANGE]+[GRAYBAR]*8+[BLUE]
ax.bar(range(10),a,width=0.62,color=cols,edgecolor=SURF,linewidth=2)
for i,v in enumerate(a):
    ax.text(i,v+(0.06 if v>=0 else -0.06),pct(v,2,True),ha='center',va='bottom' if v>=0 else 'top',fontsize=14,fontweight='bold')
ax.axhline(0,color=MUTED,lw=1)
ax.set_xticks(range(10)); ax.set_xticklabels(['1\nen çöp']+[str(i) for i in range(2,10)]+['10\nen kaliteli'],fontsize=13,color=INK)
ax.set_ylim(min(a)-0.5,max(a)+0.75); ax.set_yticks([])
q=T.loc['QMJ']; hl=T.loc['H-L']
ax.text(0.13,0.98,f"Ana sonuç: QMJ portföyü (makaledeki kurulum, kaliteli %30 − çöp %30, büyüklüğe göre dengeli): ayda {pct(q.a_3f,2,True)} (t={tr(q.t_3f,1)})\nYalnız uç dilimler, 10. grup − 1. grup: ayda {pct(hl.a_3f,2,True)} (t={tr(hl.t_3f,1)}). Uç dilimler daha seçici olduğu için fark daha büyük",
   transform=ax.transAxes,ha='left',va='top',fontsize=13.5,color=INK2,linespacing=1.6)
fig.savefig(OUT+'2_desil_alfa.png'); plt.close(fig)

# 3 flight to quality
fig=plt.figure(figsize=(W,H),dpi=DPI)
qn=pd.qcut(mex,5,labels=False)
g=F.groupby(qn).QMJ.mean()*100; gm=mex.groupby(qn).mean()*100
header(fig,"Piyasa çöktüğünde kalite kazandırıyor",
       "Aylar piyasa getirisine göre 5 gruba ayrıldı. Her grupta QMJ'nin ortalama aylık getirisi")
ax=fig.add_axes([0.06,0.22,0.88,0.56]); clean(ax)
ax.bar(range(5),g,width=0.6,color=[BLUE if v>0 else ORANGE for v in g],edgecolor=SURF,linewidth=2)
for i,v in enumerate(g): ax.text(i,v+(0.1 if v>=0 else -0.1),pct(v,2,True),ha='center',va='bottom' if v>=0 else 'top',fontsize=16,fontweight='bold')
ax.axhline(0,color=MUTED,lw=1); ax.set_yticks([]); ax.set_ylim(min(g)-0.7,max(g)+0.7)
labs=["En kötü %20","","Orta","","En iyi %20"]
ax.set_xticks(range(5)); ax.set_xticklabels([f"{l}\npiyasa ort. {pct(m,1,True)}" if l else f"\npiyasa ort. {pct(m,1,True)}" for l,m in zip(labs,gm)],fontsize=13,color=INK)
w=pd.read_json(B+'analysis_out.json',typ='series')
w_=json.load(open(B+'analysis_out.json')); ud=w_['updown']
fig.text(0.06,0.09,"Piyasa getirisi: tüm hisselerin değer ağırlıklı aylık getirisi. "
         f"Düşen piyasada QMJ betası {tr(ud[1],2)} (t={tr(ud[4],1)}), yükselen piyasada {tr(ud[2],2)} (t={tr(ud[5],1)}).",fontsize=12.5,color=INK2)
fig.savefig(OUT+'3_krizde_kalite.png'); plt.close(fig)

# 4 price of quality
C=pd.read_csv(B+'decile_chars.csv',index_col=0)
fig=plt.figure(figsize=(W,H),dpi=DPI)
header(fig,"Kalitenin fiyatı var ama yeterince değil",
       "Kalite onlu grubuna göre medyan PD/DD. Kaliteli hisseler daha pahalı, yine de sonraki aylarda daha çok kazandırdı")
ax=fig.add_axes([0.06,0.16,0.88,0.62]); clean(ax)
ax.bar(range(10),C.PB,width=0.62,color=[ORANGE]+[GRAYBAR]*8+[BLUE],edgecolor=SURF,linewidth=2)
for i,v in enumerate(C.PB): ax.text(i,v+0.05,tr(v,2),ha='center',va='bottom',fontsize=14,fontweight='bold')
ax.set_yticks([]); ax.set_ylim(0,C.PB.max()+0.6)
ax.set_xticks(range(10)); ax.set_xticklabels(['1\nen çöp']+[str(i) for i in range(2,10)]+['10\nen kaliteli'],fontsize=13,color=INK)
po=w['poq']; r2=w['poq_R2']
ax.text(0.02,0.97,f"Her ay log(PD/DD) z-skoru ~ kalite + büyüklük: kalite katsayısı {tr(po['b2'][0],2)} (t={tr(po['b2'][1],0)}), açıklama gücü yalnızca %{tr(r2['R2']*100,0)}",
        transform=ax.transAxes,fontsize=13.5,color=INK2,va='top')
fig.savefig(OUT+'4_kalitenin_fiyati.png'); plt.close(fig)

# 5 persistence
P=pd.read_csv(B+'persistence.csv',index_col=0)
fig=plt.figure(figsize=(W,H),dpi=DPI)
header(fig,"Kalite kalıcı ama sonsuza kadar değil",
       "Bugünkü kalite onlu grubunun 1, 3 ve 5 yıl sonraki ortalama kalite skoru (z)")
ax=fig.add_axes([0.06,0.20,0.80,0.58]); clean(ax)
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v,p: tr(v,1)))
sty={'t+0':(INK,2.6,'Bugün'),'t+12':(BLUE,2.4,'1 yıl sonra'),'t+36':(BLUEL,2.2,'3 yıl sonra'),'t+60':(GRAYBAR,2.2,'5 yıl sonra')}
for c,(col,lw,lab) in sty.items():
    ax.plot(range(1,11),P[c],color=col,lw=lw,marker='o',ms=8,mec=SURF,mew=2)
    ax.text(10.15,P[c].iloc[-1],lab,color=INK if c=='t+0' else INK2,fontsize=13,va='center',fontweight='bold' if c=='t+0' else None)
ax.axhline(0,color=MUTED,lw=1)
ax.set_xticks(range(1,11)); ax.set_xticklabels(['1\nen çöp']+[str(i) for i in range(2,10)]+['10\nen kaliteli'],fontsize=13,color=INK)
ax.set_xlim(0.7,11.2)
fig.text(0.06,0.085,"Sıra korelasyonu: 1 yıl sonra 0,59 · 3 yıl sonra 0,38 · 5 yıl sonra 0,14. 5 yıllık ufuk 2011–2021 oluşumlarını kapsıyor.",fontsize=12.5,color=INK2)
fig.savefig(OUT+'5_kalicilik.png'); plt.close(fig)
print(os.listdir(OUT))

# 6 currency stress
import json
R=json.load(open(B+'robust_out.json'))['stress_dep']
fig=plt.figure(figsize=(W,H),dpi=DPI)
header(fig,"Kur şokunda kalite kalkan oldu",
       "Aylar dolar/TL değişimine göre 5 gruba ayrıldı. Her grupta QMJ'nin ortalama aylık getirisi")
ax=fig.add_axes([0.06,0.22,0.88,0.56]); clean(ax)
g=R['quint']; xq=R['xq']
ax.bar(range(5),g,width=0.6,color=[BLUE if v>0 else ORANGE for v in g],edgecolor=SURF,linewidth=2)
for i,v in enumerate(g): ax.text(i,v+(0.1 if v>=0 else -0.1),pct(v,2,True),ha='center',va='bottom' if v>=0 else 'top',fontsize=16,fontweight='bold')
ax.axhline(0,color=MUTED,lw=1); ax.set_yticks([]); ax.set_ylim(min(g)-0.7,max(g)+0.7)
labs=["TL değer kazandı","","","","En sert değer kaybı"]
ax.set_xticks(range(5)); ax.set_xticklabels([f"{l}\ndolar/TL ort. {pct(m,1,True)}" if l else f"\ndolar/TL ort. {pct(m,1,True)}" for l,m in zip(labs,xq)],fontsize=13,color=INK)
fig.text(0.06,0.09,f"Dolar/TL'deki %1'lik artış QMJ'ye ayda +{tr(R['slope'],2)} puan getiri ile eşleşiyor (t={tr(R['t'],1)}); piyasa getirisi sabitlendiğinde de geçerli (t={tr(R['t_ctrl'],1)}).",fontsize=12.5,color=INK2)
fig.savefig(OUT+'6_kur_sokunda_kalite.png'); plt.close(fig)

# 0 cover: systematic, all 99 months sorted by market return
qn0=pd.qcut(mex,5,labels=False); gq=F.groupby(qn0).QMJ.mean()*100; gm0=mex.groupby(qn0).mean()*100
fig=plt.figure(figsize=(W,H),dpi=DPI)
fig.text(0.05,0.93,"BIST'in en kötü aylarında kalite fark yarattı",fontsize=34,fontweight="bold",va="top")
fig.text(0.05,0.85,f"2011–2026'daki {len(F)} ay, piyasanın aylık getirisine göre 5 eşit gruba ayrıldı. Her grupta piyasanın ve\n\u201ckaliteliyi al, çöpü sat\u201d portföyünün (QMJ) ortalama aylık getirisi",fontsize=16,color=INK2,va="top",linespacing=1.45)
ax=fig.add_axes([0.05,0.21,0.90,0.52]); clean(ax); ax.grid(False)
w=0.36
for i in range(5):
    m_,q_=gm0.iloc[i],gq.iloc[i]
    ax.bar(i-w/2-0.01,m_,width=w,color=GRAYBAR,edgecolor=SURF,linewidth=2)
    ax.bar(i+w/2+0.01,q_,width=w,color=BLUE if q_>0 else ORANGE,edgecolor=SURF,linewidth=2)
    ax.text(i-w/2-0.01,m_+(0.4 if m_>=0 else -0.4),pct(m_,1,True),ha='center',va='bottom' if m_>=0 else 'top',fontsize=15,color=INK2)
    ax.text(i+w/2+0.01,q_+(0.4 if q_>=0 else -0.4),pct(q_,1,True),ha='center',va='bottom' if q_>=0 else 'top',fontsize=19,fontweight='bold',color=INK)
ax.axhline(0,color=MUTED,lw=1.2); ax.set_yticks([]); ax.set_ylim(-10.5,18.5)
ax.set_xticks(range(5)); ax.set_xticklabels(["En kötü %20","2. grup","3. grup","4. grup","En iyi %20"],fontsize=15,color=INK,fontweight='bold')
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=GRAYBAR,label='Piyasa'),Patch(color=BLUE,label='Kalite eksi çöp (QMJ)')],loc='upper left',frameon=False,fontsize=15,ncol=2,bbox_to_anchor=(0,1.08))
ud=json.load(open(B+'analysis_out.json'))['updown']
fig.text(0.05,0.085,f"Düşen piyasada QMJ betası {tr(ud[1],2)} (t={tr(ud[4],1)}). Asness-Frazzini-Pedersen (2019) tanımlarıyla BIST'te finans dışı şirketler, değer ağırlıklı.",fontsize=13,color=INK2)
fig.text(0.05,0.035,"Kaynak: KAP, Borsa İstanbul bültenleri, İş Yatırım, Fintables, TCMB EVDS; kottan çıkan şirketler dahil; hesaplama @restinmarket. QMJ: kaliteli hisseler uzun, çöp hisseler kısa.",fontsize=11,color=MUTED)
fig.text(0.95,0.035,"@restinmarket",fontsize=13,color=MUTED,ha="right",fontweight="bold")
fig.savefig(OUT+'0_kapak.png'); plt.close(fig)
