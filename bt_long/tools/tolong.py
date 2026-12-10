import pandas as pd,numpy as np
P=pd.read_csv('panel_raw.csv')
names=['pb','sat','bk','nk','eb','pt','su','bu','nu','nq','ak','cx','cu','ta','oz','mi','ac','lc','fb','wa','re','ps']
rows=[]
for s,(off) in [('a',0),('b',1)]:
    d=P[['k','h']+[n+s for n in names]].copy(); d.columns=['k','h']+names
    y=d.h//10; half=d.h%10
    d['q']=y*10+(half-1)*2+1+off   # quarter index 1..4
    rows.append(d.drop(columns='h'))
L=pd.concat(rows); L=L[L[names].notna().any(axis=1)].sort_values(['k','q'])
L['y']=L.q//10; L['qq']=L.q%10
L.to_csv('panel_q.csv',index=False)
print(len(L))
m=L.groupby('q').agg(n=('k','size'),ta=('ta','count'),nk=('nk','count'),nu=('nu','count'),nq=('nq','count'),ak=('ak','count'),cu=('cu','count'),pb=('pb','count'))
print(m.to_string())
