exec(open('charts.py').read().split('# 1 cumulative')[0])
L=pd.read_csv(B+'legs_main_TL.csv',index_col=0)
d=pd.to_datetime([f"{i//100}-{i%100:02d}-15" for i in L.index])
c={k:(1+L[s]).cumprod() for k,s in [('cop','Lo'),('kal','H'),('mkt','MKT')]}
fig=plt.figure(figsize=(W,H),dpi=DPI)
header(fig,"Sadece çöp hisseleri alsaydık",
       "1 TL'nin değeri, TL bazında, logaritmik ölçek. Kalite notuna göre en alt %30 (çöp), en üst %30 (kaliteli) ve piyasa")
ax=fig.add_axes([0.06,0.13,0.80,0.66]); clean(ax)
ax.set_yscale('log')
# çöp rallisi dönemleri: 3 aylık QMJ <= -%10 olan pencereler
q=L.H-L.Lo; c3=(1+q).rolling(3).apply(np.prod,raw=True)-1
ends=list(c3[c3<=-0.10].index); idx=list(L.index)
spans=[]
for e in ends:
    i=idx.index(e); s=i-2
    if spans and s<=spans[-1][1]+1: spans[-1][1]=i
    else: spans.append([s,i])
for s,e in spans: ax.axvspan(d[s]-pd.Timedelta(days=15),d[e]+pd.Timedelta(days=15),color=ORANGE,alpha=0.10,lw=0)
ax.plot(d,c['mkt'],color=GRAYBAR,lw=2.2); ax.plot(d,c['kal'],color=BLUE,lw=2.6); ax.plot(d,c['cop'],color=ORANGE,lw=2.6)
for k,lab,col in [('kal','Kaliteli',BLUE),('mkt','Piyasa',INK2),('cop','Çöp',ORANGE)]:
    v=c[k].iloc[-1]; ax.text(d[-1],v,f"  {lab}\n  {tr(v,1)} TL",color=col,fontsize=13.5,fontweight='bold',va='center')
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v,p: tr(v,0) if v>=1 else tr(v,1)))
ax.set_yticks([1,2,5,10,20,50,100]); ax.set_ylabel("1 TL'nin değeri (log ölçek)",color=INK2)
ax.text(d[30],ax.get_ylim()[1]*0.85,"Turuncu alanlar: çöp rallileri\n(3 ayda QMJ −%10'dan kötü)",fontsize=12,color=ORANGE,ha="left",va="top")
fig.savefig(OUT+'10_sadece_cop.png'); plt.close(fig)
yr=L.index//100
print({k:round(v.iloc[-1],1) for k,v in c.items()})
print('yıllık bileşik %:',{k:round((v.iloc[-1]**(12/len(v))-1)*100,1) for k,v in c.items()})
print(pd.DataFrame({k:L[s].groupby(yr).apply(lambda x:((1+x).prod()-1)*100) for k,s in [('çöp','Lo'),('kaliteli','H'),('piyasa','MKT')]}).round(0).T.to_string())
print('spans',[(idx[s],idx[e]) for s,e in spans])
