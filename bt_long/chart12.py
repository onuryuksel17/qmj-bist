exec(open('charts.py').read().split('# 1 cumulative')[0])
L=pd.read_csv(B+'legs_main_TL.csv',index_col=0)
mk=pd.read_csv(B+'mkt_xu100.csv').set_index('ym'); xr=mk.close.pct_change().reindex(L.index)
d=pd.to_datetime([f"{i//100}-{i%100:02d}-15" for i in L.index]); idx=list(L.index)
cj=(1+L.Lo).cumprod(); cx=(1+xr).cumprod()
rel=cj/cx*100
r12=((1+L.Lo).rolling(12).apply(np.prod,raw=True)/(1+xr).rolling(12).apply(np.prod,raw=True)-1)*100
fig=plt.figure(figsize=(W,H),dpi=DPI)
header(fig,"Çöp hisseler BIST 100'e karşı",
       "Üstte: çöp hisselerin (kalite notunda en alt %30) BIST 100'e göre birikimli performansı, 2011 = 100. Altta: son 12 aydaki fark")
ax=fig.add_axes([0.06,0.42,0.88,0.38]); clean(ax)
ax.axhline(100,color=MUTED,lw=1); ax.plot(d,rel,color=ORANGE,lw=3)
for ym,lab,dy in [(201810,"2018 kur şoku",-34),(202212,"2022 zirvesi",22),(202609,"Eylül 2026",-34)]:
    i=idx.index(ym); ax.annotate(f"{lab}: {tr(rel.iloc[i],0)}",(d[i],rel.iloc[i]),xytext=(0,dy),textcoords='offset points',ha='center',fontsize=12.5,color=INK,arrowprops=dict(arrowstyle='-',color=MUTED,lw=1))
ax.set_ylim(rel.min()*0.75,rel.max()*1.2); ax.set_xticklabels([])
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v,p: tr(v,0)))
ax2=fig.add_axes([0.06,0.13,0.88,0.25]); clean(ax2)
v=r12.values; ax2.bar(d,v,width=25,color=[ORANGE if x>0 else BLUE for x in np.nan_to_num(v)])
ax2.axhline(0,color=MUTED,lw=1)
ax2.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v,p: ('+' if v>0 else '')+tr(v,0)+'%' if v!=0 else '0'))
ax2.text(d[14],np.nanmax(v)*0.85,"Turuncu: son 12 ayda çöp BIST 100'ü geçti   Mavi: geride kaldı",fontsize=12,color=INK2)
fig.text(0.06,0.065,"BIST 100 fiyat endeksi, temettüsüz; çöp portföyü temettü dahil. Bu nedenle fark çöp lehine yılda birkaç puan iyimser.",fontsize=12,color=INK2)
fig.savefig(OUT+'12_cop_vs_bist100.png'); plt.close(fig)
print('son',round(rel.iloc[-1],1),'zirve',round(rel.max(),1),idx[int(rel.values.argmax())],'dip',round(rel.min(),1),idx[int(rel.values.argmin())])
pos=r12>0; print('12a farkı pozitif ay oranı',round(pos.mean()*100,0))
# 12 aylık farkın en yüksek olduğu dönemler
print(r12.sort_values(ascending=False).head(8).round(0).to_dict()); print(r12.sort_values().head(6).round(0).to_dict())
