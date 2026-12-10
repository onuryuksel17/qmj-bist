"""İş Yatırım MaliTablo (XI_29, cumulative YTD flows) -> quarterly panel rows in panel_q.csv units.
TL values in 1e4 TL, USD in 1e3 USD, ps in 1e3 shares (paid-in capital, 1 TL nominal).
Cash-flow statement is mostly missing before 2016 in this source, so (as in AFP's balance-sheet definitions):
  ak = DP - dWC  (WC = CA - cash - (CL - ST debt - tax payable)),  cx = -(dPPE + DP), capex floored at 0.
"""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import json, glob, os, numpy as np, pandas as pd
R = QMJ_ROOT + 'isy/raw/'
BAL = {'ta': ['1BL'], 'oz': ['2O'], 'mi': ['2ODA'], 'ac': ['1A'], 'lc': ['2A'], 'cash': ['1AA'],
       'stdebt': ['2AA'], 'ltdebt': ['2BA'], 'taxp': ['2AAGD'], 're1': ['2OCE'], 're2': ['2OCF'], 'ps': ['2OA'],
       'ppe': ['1BG'], 'intg': ['1BH']}
FLOW = {'sat': '3C', 'bk': '3D', 'nk': '3Z', 'pt': '3I', 'fin_i': '3HB', 'fin_e': '3HC', 'dp': '4B', 'gp2': '3CAB'}

def num(v):
    try: return float(v)
    except (TypeError, ValueError): return np.nan

def load_firm(k):
    rows = []
    for f in sorted(glob.glob(f'{R}{k}_*.json')):
        y = int(os.path.basename(f).split('_')[1][:4])
        v = {it['itemCode']: it for it in json.load(open(f)).get('value', [])}
        if '1BL' not in v: continue
        for i, qq in zip(range(1, 5), (4, 3, 2, 1)):
            r = {'k': k, 'y': y, 'qq': qq}
            for c, codes in BAL.items(): r[c] = num(v.get(codes[0], {}).get(f'value{i}'))
            for c, code in FLOW.items(): r['c_'+c] = num(v.get(code, {}).get(f'value{i}'))
            if np.isnan(r['ta']) or r['ta'] == 0: continue
            rows.append(r)
    return pd.DataFrame(rows)

def build(codes, usd_q):
    out = []
    for k in codes:
        d = load_firm(k)
        if d.empty: continue
        d = d.drop_duplicates(['y', 'qq'], keep='last')
        d['qi'] = d.y*4 + d.qq - 1
        d = d.set_index('qi').reindex(range(d.qi.min(), d.qi.max()+1)); d['k'] = k
        d['y'] = d.index//4; d['qq'] = d.index % 4 + 1
        d['c_bk'] = d.c_bk.fillna(d.c_gp2)
        # quarterly flows from cumulative YTD
        for c in FLOW:
            cum = d['c_'+c]
            prev = cum.shift(1).where(d.qq > 1, 0.0)
            d['q_'+c] = cum - prev
        d['q_eb'] = d.q_pt - d.q_fin_i.fillna(0) - d.q_fin_e.fillna(0)     # EBIT = pre-tax + net financial expense
        d['wc'] = (d.ac - d.cash.fillna(0)) - (d.lc - d.stdebt.fillna(0) - d.taxp.fillna(0))
        d['ppei'] = d.ppe.fillna(0) + d.intg.fillna(0)
        d['q_ak'] = d.q_dp - d.wc.diff()
        d['q_capex'] = d.ppei.diff() + d.q_dp
        d = d.join(usd_q, how='left')
        ttm = lambda s: s.rolling(4, min_periods=4).sum()
        o = pd.DataFrame({'k': k, 'y': d.y, 'qq': d.qq})
        for c in ['sat', 'bk', 'nk', 'pt', 'eb', 'dp']:
            o[c] = ttm(d['q_'+c])/1e4
        o['ak'] = ttm(d.q_ak)/1e4
        cap = ttm(d.q_capex)
        o['cx'] = -cap.clip(lower=0)/1e4
        for c, src in (('su', 'sat'), ('bu', 'bk'), ('nu', 'nk')):
            o[c] = ttm(d['q_'+src]/d.usd)/1e3
        o['cu'] = ttm((d.q_ak - d.q_capex.clip(lower=0))/d.usd)/1e3
        o['nq'] = d.q_nk/1e4
        for c in ['ta', 'oz', 'mi', 'ac', 'lc']: o[c] = d[c]/1e4
        o['fb'] = (d.stdebt.fillna(0) + d.ltdebt.fillna(0))/1e4
        o['wa'] = (-d.cash.fillna(0) + d.stdebt.fillna(0) + d.taxp.fillna(0))/1e4
        o['re'] = (d.re1.fillna(0) + d.re2.fillna(0))/1e4
        o['ps'] = d.ps/1e3
        o = o[d.ta.notna().values]
        out.append(o)
    P = pd.concat(out).reset_index(drop=True)
    P['q'] = P.y*10 + P.qq
    # conservative publication dates: Q1/Q3 +60, Q2 +70, Q4 +75 days after period end (consolidated statutory deadlines)
    pe = pd.to_datetime(P.y.astype(str) + '-' + (P.qq*3).astype(str) + '-01') + pd.offsets.MonthEnd(0)
    lag = P.qq.map({1: 60, 2: 70, 3: 60, 4: 75})
    P['pb'] = (pe + pd.to_timedelta(lag, unit='D')).dt.strftime('%Y%m%d').astype(int)
    return P

def usd_quarterly():
    a = pd.read_csv(QMJ_ROOT + 'ext/usd_avg_old.csv')
    fx = pd.read_csv(QMJ_ROOT + 'bt_long/fx_monthly.csv')
    a = pd.concat([a, fx[fx.ym >= 201401][['ym', 'usdtry']].rename(columns={'usdtry': 'usd_avg'})])   # 2014+: month-end as proxy
    a['qi'] = (a.ym//100)*4 + (a.ym % 100 - 1)//3
    return a.groupby('qi').usd_avg.mean().rename('usd').to_frame()

if __name__ == '__main__':
    U = pd.read_csv(QMJ_ROOT + 'bt_long/univ.csv').k.tolist()
    P = build(U, usd_quarterly())
    P.to_csv(QMJ_ROOT + 'ext/panel_isy.csv', index=False)
    print(P.shape, P.k.nunique(), P.y.min(), P.y.max())
