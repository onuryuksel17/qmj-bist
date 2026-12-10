"""İş Yatırım daily prices (2005-2017) -> monthly stats + quarterly 3-day corr stats (stock vs XU100).
HGDG_KAPANIS = adjusted close (4 decimals) -> daily log returns, vol, corr.
HG_KAPANIS = raw close, PD = point-in-time market cap (TL), END_DEGER = XU100.
Monthly total return = adjusted-close ratio (checked against raw*corporate-action factors)."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import json, glob, os, numpy as np, pandas as pd
D = QMJ_ROOT + 'isy/px/'
mrows, qrows, chk = [], [], []
for f in sorted(glob.glob(D+'*.json')):
    k = os.path.basename(f)[:-5]
    v = json.load(open(f)).get('value') or []
    if not v: continue
    d = pd.DataFrame(v)
    d['t'] = pd.to_datetime(d.HGDG_TARIH, format='%d-%m-%Y')
    d = d.sort_values('t').drop_duplicates('t')
    d = d[(d.HGDG_KAPANIS > 0) & (d.HG_KAPANIS > 0)]
    if len(d) < 30: continue
    d['r'] = np.log(d.HGDG_KAPANIS).diff()
    d['m'] = np.log(d.END_DEGER).diff()
    d['ym'] = d.t.dt.year*100 + d.t.dt.month
    g = d.groupby('ym')
    M = pd.DataFrame({'n1': g.r.count(), 's1': g.r.sum(), 'q1': (d.r**2).groupby(d.ym).sum(),
                      'padj': g.HGDG_KAPANIS.last(), 'raw': g.HG_KAPANIS.last(), 'pd': g.PD.last(), 'sermaye': g.SERMAYE.last(),
                      'last': g.t.last()}).reset_index()
    M['k'] = k; mrows.append(M)
    # 3-day overlapping returns on the firm's own trading days (index on the same days)
    d['x3'] = np.log(d.HGDG_KAPANIS).diff(3); d['y3'] = np.log(d.END_DEGER).diff(3)
    d['qi'] = d.t.dt.year*4 + (d.t.dt.month-1)//3
    e = d.dropna(subset=['x3', 'y3'])
    Q = e.groupby('qi').agg(n=('x3', 'size'), sx=('x3', 'sum'), sy=('y3', 'sum'))
    Q['xx'] = (e.x3**2).groupby(e.qi).sum(); Q['yy'] = (e.y3**2).groupby(e.qi).sum(); Q['xy'] = (e.x3*e.y3).groupby(e.qi).sum()
    Q = Q.reset_index(); Q['k'] = k; qrows.append(Q)
M = pd.concat(mrows); Q = pd.concat(qrows)
M.to_csv(QMJ_ROOT + 'ext/isy_px_monthly.csv', index=False); Q.to_csv(QMJ_ROOT + 'ext/isy_corrq.csv', index=False)
print(M.shape, M.k.nunique(), Q.shape)
