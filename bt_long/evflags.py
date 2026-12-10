"""Classify each corporate action as already adjusted (1) or NOT adjusted (0) in the Fintables price series,
and locate the month in which an unadjusted jump sits. Output: ev_flags.csv"""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd, numpy as np
B=QMJ_ROOT + 'bt_long/'
c=pd.read_csv(B+'ca_all.csv').rename(columns={'div':'dv'})
u=pd.read_csv(B+'univ.csv'); c=c[c.kod.isin(u.k)].copy()
c['ym']=c.date.str[:4].astype(int)*100+c.date.str[5:7].astype(int)
c['share']=(c.r!=0)|(c.b!=0)
c['ls']=np.log(c.split)
E=pd.read_csv(B+'evmonths.csv').set_index(['kod','ym'])
D=pd.read_csv(B+'divday.csv'); D['lr']=np.log(D.rr); D=D.set_index(['kod','dd']).lr
def nb(ym,d):
    y,m=divmod(ym,100); m+=d
    if m==0: y,m=y-1,12
    if m==13: y,m=y+1,1
    return y*100+m
c['adj']=1; c['jym']=c.ym; c['how']='assumed'
for i,r in c.iterrows():
    if r.share and abs(r.ls)>0.10:
        best=None
        for d in (0,-1,1):
            key=(r.kod,nb(r.ym,d))
            if key in E.index:
                e=E.loc[key]
                ext=e.mnr if r.ls>0 else e.mxr
                sc=abs(np.log(ext)+r.ls)
                if best is None or sc<best[0]: best=(sc,key[1])
        tol=0.03 if abs(r.ls)<np.log(1.25) else (0.08 if abs(r.ls)<np.log(1.5) else 0.115)
        if best and best[0]<tol: c.loc[i,['adj','jym','how']]=[0,best[1],'jump']
        else: c.loc[i,'how']='nojump'
    elif (not r.share) and r.split>1.015 and (r.kod,r.date) in D.index:
        lr=D[(r.kod,r.date)]
        thr=-0.5*r.ls if r.ym>=202201 else -0.75*r.ls
        c.loc[i,'how']='divday'
        if lr<thr: c.loc[i,['adj','how']]=[0,'divday_unadj']
c.to_csv(B+'ev_flags.csv',index=False)
print(c.groupby(['share','how']).size())
print(c[(c.adj==0)&c.share][['date','kod','r','b','split','jym']].to_string())
