"""Monthly price stats 2005-2013 (same layout as px_monthly). Trading-day index n counted from 2004-12-01;
n_new = n_old + 2199 for the 2014+ file (old index base 2013-12-01)."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import sys, pandas as pd
NY = pd.read_csv(QMJ_ROOT + 'ext/ny_pre2014.csv')
B0, B1 = '2004-12-01', '2014-01-01'
D = (f"(SELECT a.zaman_utc t, COUNT(*) n FROM endeks_mumlar_gunluk_gh a JOIN endeks_mumlar_gunluk_gh b ON b.zaman_utc<=a.zaman_utc "
     f"WHERE a.kod='XU100' AND b.kod='XU100' AND a.zaman_utc>=TIMESTAMP '{B0}' AND a.zaman_utc<TIMESTAMP '{B1}' AND b.zaman_utc>=TIMESTAMP '{B0}' GROUP BY 1)")
def S(L): return (f"(SELECT m.kod k, m.zaman_utc+INTERVAL '3 hours' t, d.n, m.kapanis p FROM mumlar_gunluk_gh m JOIN {D} d ON d.t=m.zaman_utc "
                  f"WHERE m.kod IN {L} AND m.zaman_utc>=TIMESTAMP '{B0}' AND m.zaman_utc<TIMESTAMP '{B1}' AND m.kapanis>0)")
def build(codes):
    L = "(" + ",".join(f"'{c}'" for c in codes) + ")"
    i0 = f"SELECT s1.k, s1.t, s1.n, s1.p, (s1.p-s0.p)/(s1.p+s0.p) u FROM {S(L)} s1 LEFT JOIN {S(L)} s0 ON s0.k=s1.k AND s0.n=s1.n-1"
    i1 = f"SELECT k, t, n, p, 2*(u+u*u*u/3+u*u*u*u*u/5) r FROM ({i0}) a"
    inner = (f"SELECT k, EXTRACT(YEAR FROM t) y, EXTRACT(MONTH FROM t) mo, COUNT(r) n1, ROUND((SUM(r))::numeric,6) s1, ROUND((SUM(r*r))::numeric,7) q1, "
             f"MAX(n*1e11+ROUND((p*1e6)::numeric)) cd FROM ({i1}) b GROUP BY 1,2,3")
    cols = ", ".join(f"MAX(CASE WHEN mo={m} THEN {c} END) {c}{m}" for m in range(1, 13) for c in ['n1', 's1', 'q1', 'cd'])
    return f"SELECT k, y, {cols} FROM ({inner}) z GROUP BY 1,2 ORDER BY 1,2 LIMIT 300"
def chunks(cap=175):
    ch, cur, s = [], [], 0
    for k, n in NY.values:
        if s+n > cap: ch.append(cur); cur, s = [], 0
        cur.append(k); s += n
    ch.append(cur); return ch
if __name__ == '__main__':
    CH = chunks()
    if sys.argv[1] == 'n': print(len(CH), [len(c) for c in CH])
    else: print(build(CH[int(sys.argv[1])]))
