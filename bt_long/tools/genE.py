import pandas as pd, numpy as np, json
c=pd.read_csv('ca_all.csv'); u=pd.read_csv('univ.csv'); c=c[c.kod.isin(u.k)]
c['d']=pd.to_datetime(c.date)
e=c[np.log(c.split).abs()>np.log(1.02)]
rows=set()
for _,r in e.iterrows():
    y,m,dd=r.d.year,r.d.month,r.d.day
    rows.add((r.kod,y*100+m))
    if dd>=25: rows.add((r.kod,(y*100+m+1) if m<12 else (y+1)*100+1))
    if dd<=5: rows.add((r.kod,(y*100+m-1) if m>1 else (y-1)*100+12))
rows=sorted(rows)
print(len(rows))
def rng(ym):
    y,m=divmod(ym,100); s=pd.Timestamp(y,m,1)-pd.Timedelta(hours=3); e=(pd.Timestamp(y,m,1)+pd.offsets.MonthBegin(1))-pd.Timedelta(hours=3)
    return s.strftime('%Y-%m-%d %H:%M'), e.strftime('%Y-%m-%d %H:%M')
chunks=[rows[i:i+290] for i in range(0,len(rows),290)]
sqls=[]
for ch in chunks:
    ks=sorted(set(k for k,_ in ch)); y0=min(ym for _,ym in ch)//100
    conds=' OR '.join(f"(kod='{k}' AND t>=TIMESTAMP '{rng(ym)[0]}' AND t<TIMESTAMP '{rng(ym)[1]}')" for k,ym in ch)
    kl=','.join(f"'{k}'" for k in ks)
    sql=f"""SELECT kod, ym, MAX(CASE WHEN ra=1 THEN pc END) c0, MAX(CASE WHEN rd=1 THEN c END) c1, ROUND(MIN(c/pc)::numeric,5) mnr, ROUND(MAX(c/pc)::numeric,5) mxr, COUNT(*) nd FROM (SELECT kod, t, c, pc, EXTRACT(YEAR FROM t+INTERVAL '3 hours')*100+EXTRACT(MONTH FROM t+INTERVAL '3 hours') ym, ROW_NUMBER() OVER (PARTITION BY kod, EXTRACT(YEAR FROM t+INTERVAL '3 hours'), EXTRACT(MONTH FROM t+INTERVAL '3 hours') ORDER BY t) ra, ROW_NUMBER() OVER (PARTITION BY kod, EXTRACT(YEAR FROM t+INTERVAL '3 hours'), EXTRACT(MONTH FROM t+INTERVAL '3 hours') ORDER BY t DESC) rd FROM (SELECT kod, zaman_utc t, kapanis c, LAG(kapanis) OVER (PARTITION BY kod ORDER BY zaman_utc) pc FROM mumlar_gunluk_gh WHERE kod IN ({kl}) AND zaman_utc>=TIMESTAMP '2013-11-01') a WHERE {conds}) b GROUP BY kod, ym ORDER BY kod, ym LIMIT 300"""
    sqls.append(sql)
json.dump(sqls,open('evq/sqls.json','w')); print([len(s) for s in sqls])
