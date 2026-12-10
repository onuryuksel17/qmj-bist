import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..', '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import sys,pandas as pd
sys.path.insert(0,QMJ_ROOT + 'bt_long/tools')
from genB import S,M
U=pd.read_csv(QMJ_ROOT + 'bt_long/univ.csv').k.tolist()
def build(codes, y0=2017, y1=2026, months=None):
    L="("+",".join(f"'{c}'" for c in codes)+")"
    i0=(f"SELECT s1.k, s1.t, (s1.p-s0.p)/(s1.p+s0.p) ux, (m1.p-m0.p)/(m1.p+m0.p) uy FROM {S(L)} s1 JOIN {S(L)} s0 ON s0.k=s1.k AND s0.n=s1.n-3 "
        f"JOIN {M} m1 ON m1.n=s1.n JOIN {M} m0 ON m0.n=s1.n-3 WHERE s1.t>=TIMESTAMP '2014-01-01'")
    i1=f"SELECT k, t, 2*(ux+ux*ux*ux/3+ux*ux*ux*ux*ux/5) x, 2*(uy+uy*uy*uy/3+uy*uy*uy*uy*uy/5) y FROM ({i0}) a"
    w="OVER (PARTITION BY k ORDER BY t)"
    i2=(f"SELECT k, EXTRACT(YEAR FROM t)*12+EXTRACT(MONTH FROM t) ix, SUM(1) {w} n, SUM(x) {w} sx, SUM(x*x) {w} sxx, SUM(y) {w} sy, SUM(y*y) {w} syy, SUM(x*y) {w} sxy, "
        f"ROW_NUMBER() OVER (PARTITION BY k, EXTRACT(YEAR FROM t), EXTRACT(MONTH FROM t) ORDER BY t DESC) rn FROM ({i1}) c")
    e=f"SELECT k, ix, n, sx, sxx, sy, syy, sxy FROM ({i2}) d WHERE rn=1"
    j=(f"SELECT e1.k, e1.ix, e1.n-COALESCE(e0.n,0) n, e1.sx-COALESCE(e0.sx,0) sx, e1.sxx-COALESCE(e0.sxx,0) sxx, e1.sy-COALESCE(e0.sy,0) sy, "
       f"e1.syy-COALESCE(e0.syy,0) syy, e1.sxy-COALESCE(e0.sxy,0) sxy FROM e e1 LEFT JOIN e e0 ON e0.k=e1.k AND e0.ix=e1.ix-60 WHERE e1.ix>={y0*12+1} AND e1.ix<={y1*12+12}")
    r=f"SELECT k, ix, CASE WHEN n>=750 THEN ROUND(((CASE WHEN n*sxy-sx*sy>=0 THEN 1 ELSE 0-1 END)*(n*sxy-sx*sy)*(n*sxy-sx*sy)/((n*sxx-sx*sx)*(n*syy-sy*sy)))::numeric,5) END rho FROM ({j}) f"
    cols=", ".join(f"MAX(CASE WHEN ix={y*12+m} THEN rho END) r{y}{m:02d}" for y in range(y0,y1+1) for m in range(1,13))
    return f"WITH e AS ({e}) SELECT k, {cols} FROM ({r}) g GROUP BY 1 ORDER BY 1 LIMIT 300"
if __name__=='__main__':
    a=sys.argv[1]
    if a=='test': print(build(['BIMAS','ACSEL'],2018,2018))
    else:
        n=int(sys.argv[2]); y0,y1=int(sys.argv[3]),int(sys.argv[4]); i=int(a); print(build(U[i*n:(i+1)*n],y0,y1))
