import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
from bt import ols
import pandas as pd, numpy as np
B=QMJ_ROOT + 'bt_long/'
F=pd.read_csv(B+'fac_main_TL.csv',index_col=0); L=pd.read_csv(B+'legs_main_TL.csv',index_col=0)
fx=pd.read_csv(B+'fx_monthly.csv').set_index('ym')
raw=open('/tmp/claude-0/-home-claude/2abf2ef7-44d5-55f3-91c1-2ecdbd35a73d/scratchpad/cpi.txt').read().strip().split('|')
cpi=pd.Series({int(a.split('-')[0])*100+int(a.split('-')[1].split()[0]): float(a.split()[1]) for a in raw})
mk=pd.read_csv(B+'mkt_xu100.csv').set_index('ym'); xu=mk.close
cds=pd.read_csv(B+'cds_monthly.csv').set_index('ym').cds
idx=F.index
def lag(s,k=1):  # value known at formation (previous month end)
    s=s.copy(); pos={v:i for i,v in enumerate(s.index)}; return s.shift(k)
D=pd.DataFrame(index=idx)
D['QMJ']=F.QMJ*100; D['MKT']=F.MKT*100; D['UMD']=F.UMD*100
D['kisa']=L.kisa*100; D['uzun']=L.uzun*100
# değişkenler (o ay ve önceki dönem)
mret=xu.pct_change()
D['mkt_past12']=( (1+mret).rolling(12).apply(np.prod,raw=True)-1).shift(1).reindex(idx)*100
dd=xu/xu.cummax()-1; D['dd_prev']=dd.shift(1).reindex(idx)*100       # önceki ay sonu zirveden düşüş
D['dusd']=fx.usdtry.pct_change().reindex(idx)*100
D['dep']=fx.dep3m_pct.reindex(idx); D['ddep3']=fx.dep3m_pct.diff(3).shift(1).reindex(idx)   # son 3 ayda mevduat faizi değişimi (önceki ay sonu)
D['real']=(fx.dep3m_pct - cpi.reindex(fx.index).ffill()).shift(1).reindex(idx)              # reel faiz (önceki ay)
D['dcds']=cds.diff().reindex(idx)
pd.set_option('display.width',220)
# 1) çöp rallisi dönemleri: 3 aylık kümülatif QMJ <= -10%
c3=(1+F.QMJ).rolling(3).apply(np.prod,raw=True)-1
bad=c3[c3<=-0.10]
print('3 aylık QMJ <= -%10 biten aylar:'); print((bad*100).round(1).to_string())
# 2) koşullara göre ortalama QMJ
def by(col,q=3,labels=None):
    z=D[[col,'QMJ','MKT','kisa']].dropna(); g=pd.qcut(z[col],q,labels=labels or [f'{i+1}' for i in range(q)])
    r=z.groupby(g)[['QMJ','kisa','MKT',col]].mean().round(2); r['n']=z.groupby(g).size(); return r
for col,lab in [('mkt_past12','Önceki 12 ay BIST100 getirisi'),('dd_prev','Ay başında BIST100 zirveden uzaklık'),('real','Reel mevduat faizi (ay başı)'),('ddep3','Son 3 ayda faiz değişimi (puan)'),('dusd','Aynı ay dolar/TL değişimi'),('dcds','Aynı ay CDS değişimi')]:
    print('\n',lab); print(by(col).to_string())
# 3) çok değişkenli: aynı ay piyasa kontrol edilerek
z=D.dropna(subset=['real','ddep3','mkt_past12','dusd'])
r=ols(z.QMJ,[z.MKT,z.dusd,z.real,z.ddep3,z.mkt_past12],nw=6)
print('\nQMJ ~ MKT + dUSD + reel faiz + faiz değişimi + geçmiş 12a getiri (NW6):', np.round(r[0],3), 't', np.round(r[1],2), 'R2', round(r[2],3), 'n', r[3])
# reel faiz negatif/pozitif ve faiz indirimi
z2=D.dropna(subset=['real'])
for nm,m in [('reel faiz < 0',z2.real<0),('reel faiz >= 0',z2.real>=0)]:
    print(nm, 'n',int(m.sum()),'QMJ ort',round(z2.QMJ[m].mean(),2),'MKT',round(z2.MKT[m].mean(),2))
z3=D.dropna(subset=['ddep3'])
for nm,m in [('faiz indirimi (son 3a ≤ -1 puan)',z3.ddep3<=-1),('yatay',(z3.ddep3>-1)&(z3.ddep3<1)),('faiz artışı (≥ +1 puan)',z3.ddep3>=1)]:
    print(nm,'n',int(m.sum()),'QMJ ort',round(z3.QMJ[m].mean(),2),'MKT',round(z3.MKT[m].mean(),2))
# toparlanma: zirveden %20+ uzakken ve aynı ay piyasa yükseliyorsa
m=(D.dd_prev<=-20)&(D.MKT>0); print('Zirveden ≥%20 aşağıdayken yükselen aylar n',int(m.sum()),'QMJ',round(D.QMJ[m].mean(),2),'kisa',round(D.kisa[m].mean(),2),'| diğer yükselen aylar QMJ',round(D.QMJ[(~m)&(D.MKT>0)].mean(),2))
D.to_csv(B+'junk_rally_vars.csv')
