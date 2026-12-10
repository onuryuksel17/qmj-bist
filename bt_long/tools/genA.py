import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..', '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import sys,pandas as pd
U=pd.read_csv(QMJ_ROOT + 'bt_long/univ.csv').k.tolist()
def D(): return ("(SELECT a.zaman_utc t, COUNT(*) n FROM endeks_mumlar_gunluk_gh a JOIN endeks_mumlar_gunluk_gh b ON b.zaman_utc<=a.zaman_utc "
                 "WHERE a.kod='XU100' AND b.kod='XU100' AND a.zaman_utc>=TIMESTAMP '2013-12-01' AND b.zaman_utc>=TIMESTAMP '2013-12-01' GROUP BY 1)")
def S(L): return f"(SELECT m.kod k, m.zaman_utc+INTERVAL '3 hours' t, d.n, m.kapanis p FROM mumlar_gunluk_gh m JOIN {D()} d ON d.t=m.zaman_utc WHERE m.kod IN {L} AND m.zaman_utc>=TIMESTAMP '2013-12-01' AND m.kapanis>0)"
U_ = "((s1.p-s0.p)/(s1.p+s0.p))"
LR = f"(2*({U_}+{U_}*{U_}*{U_}/3+{U_}*{U_}*{U_}*{U_}*{U_}/5))"
def buildA(codes,y0,y1):
    L="("+",".join(f"'{c}'" for c in codes)+")"
    i0=(f"SELECT s1.k, s1.t, s1.n, s1.p, (s1.p-s0.p)/(s1.p+s0.p) u FROM {S(L)} s1 LEFT JOIN {S(L)} s0 ON s0.k=s1.k AND s0.n=s1.n-1 "
        f"WHERE s1.t>=TIMESTAMP '{y0}-01-01' AND s1.t<TIMESTAMP '{y1+1}-01-01'")
    i1=f"SELECT k, t, n, p, 2*(u+u*u*u/3+u*u*u*u*u/5) r FROM ({i0}) a"
    inner=(f"SELECT k, EXTRACT(YEAR FROM t) y, EXTRACT(MONTH FROM t) mo, COUNT(r) n1, ROUND((SUM(r))::numeric,6) s1, ROUND((SUM(r*r))::numeric,7) q1, "
           f"MAX(n*1e11+ROUND((p*1e6)::numeric)) cd FROM ({i1}) b GROUP BY 1,2,3")
    cols=", ".join(f"MAX(CASE WHEN mo={m} THEN {c} END) {c}{m}" for m in range(1,13) for c in ['n1','s1','q1','cd'])
    return f"SELECT k, y, {cols} FROM ({inner}) z GROUP BY 1,2 ORDER BY 1,2 LIMIT 300"
import pandas as pd
hc=dict(pd.read_csv(QMJ_ROOT + 'bt_long/hcount.csv').values)
def chunks(cap=290):
    ch=[];cur=[];s=0
    for c in U:
        n=min(13,int(hc.get(c,26))//2+3)
        if s+n>cap: ch.append(cur);cur=[];s=0
        cur.append(c);s+=n
    ch.append(cur); return ch
if __name__=='__main__':
    a=sys.argv[1]
    if a=='test': print(buildA(['BIMAS','ACSEL'],2016,2016))
    else:
        CH=chunks()
        if a=='n': print(len(CH),[len(c) for c in CH]); sys.exit()
        c=CH[int(a)]; print(buildA(c,2014,2026))
