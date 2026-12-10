exec(open('charts.py').read().split('# 1 cumulative')[0])
mk = pd.read_csv(B+'mkt_xu100.csv').set_index('ym'); mk['r'] = mk.close.pct_change()
F['XU100'] = mk.r.reindex(F.index).values
worst = F.XU100.nsmallest(10).index
AY = {1:'Ocak',2:'Şubat',3:'Mart',4:'Nisan',5:'Mayıs',6:'Haziran',7:'Temmuz',8:'Ağustos',9:'Eylül',10:'Ekim',11:'Kasım',12:'Aralık'}
NOT = {201306:'Fed / taper',202002:'Covid başlangıcı',201108:'Avrupa borç krizi',201810:'kur şoku',202003:'Covid',202609:'',201308:'Fed / taper',201312:'',202301:'',202312:'',201903:'yerel seçim, kur',202303:'deprem sonrası'}
lab = [f"{AY[i%100]} {i//100}" + (f"  ·  {NOT[i]}" if NOT.get(i) else '') for i in worst]
x = F.XU100[worst]*100; q = F.QMJ[worst]*100
fig = plt.figure(figsize=(W,H),dpi=DPI)
header(fig,"Borsanın en kötü 10 ayının 9'unda kalite kazandırdı",
       "2011–2026'da BIST 100'ün en çok düştüğü 10 ay ve aynı aylarda kaliteliyi al, çöpü sat portföyü (QMJ)")
ax = fig.add_axes([0.25,0.12,0.70,0.66]); clean(ax); ax.grid(False)
y = np.arange(10)[::-1]; h = 0.36
ax.barh(y+h/2, x, height=h, color=GRAYBAR, label='BIST 100')
ax.barh(y-h/2, q, height=h, color=[BLUE if v>0 else ORANGE for v in q], label='QMJ')
for yi,v in zip(y,x): ax.text(v-0.4, yi+h/2, pct(v,1,True), ha='right', va='center', fontsize=12, color=INK2)
for yi,v in zip(y,q): ax.text(v+(0.4 if v>=0 else -0.4), yi-h/2, pct(v,1,True), ha='left' if v>=0 else 'right', va='center', fontsize=13, fontweight='bold')
ax.axvline(0,color=MUTED,lw=1); ax.set_xticks([]); ax.set_yticks(y); ax.set_yticklabels(lab, fontsize=13.5, color=INK)
ax.set_xlim(min(x.min(),q.min())-4, q.max()+4)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=GRAYBAR,label='BIST 100'),Patch(color=BLUE,label='Kalite eksi çöp (QMJ)')],loc='lower right',frameon=False,fontsize=13)
fig.text(0.05,0.075,f"Ortalama: BIST 100 {pct(x.mean(),1,True)}, QMJ {pct(q.mean(),1,True)}. Aylar BIST 100'ün aylık getirisine göre seçildi.",fontsize=12.5,color=INK2)
fig.savefig(OUT+'7_en_kotu_10_ay.png'); plt.close(fig)
print(pd.DataFrame({'x':x,'q':q}).round(1))
