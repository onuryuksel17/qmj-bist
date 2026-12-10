import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..', '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import sys,json,pandas as pd
U=pd.read_csv(QMJ_ROOT + 'bt_long/univ.csv').k.tolist()
D="(SELECT a.zaman_utc t, COUNT(*) n FROM endeks_mumlar_gunluk_gh a JOIN endeks_mumlar_gunluk_gh b ON b.zaman_utc<=a.zaman_utc WHERE a.kod='XU100' AND b.kod='XU100' AND a.zaman_utc>=TIMESTAMP '2013-12-01' AND b.zaman_utc>=TIMESTAMP '2013-12-01' GROUP BY 1)"
def S(L): return f"(SELECT m.kod k, m.zaman_utc+INTERVAL '3 hours' t, d.n, m.kapanis p FROM mumlar_gunluk_gh m JOIN {D} d ON d.t=m.zaman_utc WHERE m.kod IN {L} AND m.zaman_utc>=TIMESTAMP '2013-12-01' AND m.kapanis>0)"
M=f"(SELECT d.n, x.kapanis p FROM endeks_mumlar_gunluk_gh x JOIN {D} d ON d.t=x.zaman_utc WHERE x.kod='XU100' AND x.zaman_utc>=TIMESTAMP '2013-12-01')"
def build(codes):
    L="("+",".join(f"'{c}'" for c in codes)+")"
    i0=(f"SELECT s1.k, s1.t, (s1.p-s0.p)/(s1.p+s0.p) ux, (m1.p-m0.p)/(m1.p+m0.p) uy FROM {S(L)} s1 JOIN {S(L)} s0 ON s0.k=s1.k AND s0.n=s1.n-3 "
        f"JOIN {M} m1 ON m1.n=s1.n JOIN {M} m0 ON m0.n=s1.n-3 WHERE s1.t>=TIMESTAMP '2014-01-01'")
    i1=f"SELECT k, t, 2*(ux+ux*ux*ux/3+ux*ux*ux*ux*ux/5) x, 2*(uy+uy*uy*uy/3+uy*uy*uy*uy*uy/5) y FROM ({i0}) a"
    i2=(f"SELECT k, FLOOR((EXTRACT(YEAR FROM t)-2014)/2) b, (EXTRACT(YEAR FROM t)-2014-2*FLOOR((EXTRACT(YEAR FROM t)-2014)/2))*4+EXTRACT(QUARTER FROM t) j, "
        f"COUNT(*) n3, ROUND((SUM(x))::numeric,5) sx, ROUND((SUM(x*x))::numeric,6) xx, ROUND((SUM(y))::numeric,5) sy, ROUND((SUM(y*y))::numeric,6) yy, ROUND((SUM(x*y))::numeric,6) xy FROM ({i1}) c GROUP BY 1,2,3")
    cols=", ".join(f"MAX(CASE WHEN j={j} THEN {c} END) {c}{j}" for j in range(1,9) for c in ['n3','sx','xx','sy','yy','xy'])
    return f"SELECT k, b, {cols} FROM ({i2}) z GROUP BY 1,2 ORDER BY 1,2 LIMIT 300"
if __name__=='__main__':
    a=sys.argv[1]
    if a=='test': print(build(['BIMAS','ACSEL']))
    else:
        n=int(sys.argv[2]); i=int(a); c=U[i*n:(i+1)*n]; print(build(c))
