"""Monthly market equity reconstruction (point-in-time).
ME_t = shares_t * rawprice_t ;  rawprice_t = P_adj_t * A_t ,  A_t = prod(split_e, e.date > t)
shares_t = shares_today / prod(f_e, e.date > t) where f_e = share-count factor of event e.
Also: econ_t = cumulative *economic* share index (bonus element removed) for per-share growth.
"""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd, numpy as np
B = QMJ_ROOT + 'bt_long/'

def load_px():
    p = pd.read_csv(B+'px_monthly.csv')
    rows = []
    for m in range(1, 13):
        x = p[['k', 'y', f'n1{m}', f's1{m}', f'q1{m}', f'cd{m}']].copy()
        x.columns = ['k', 'y', 'n1', 's1', 'q1', 'cd']; x['m'] = m
        rows.append(x)
    L = pd.concat(rows)
    L['ym'] = L.y*100 + L.m
    n = np.floor(L.cd/1e11)
    L['n'] = n; L['p'] = (L.cd - n*1e11)/1e6
    L = L[L.ym <= 202610].sort_values(['k', 'ym'])
    return L[['k', 'ym', 'n1', 's1', 'q1', 'n', 'p']]

def share_factor(r):
    b = r.b
    if b < 0:
        bf = b if abs(b) < 1 else b/100.0          # post-2024 rows store reductions as fractions
        return (1+bf)*(1+(r.r+r.t+r.m)/100.0)
    return 1+(r.r+b+r.t+r.m)/100.0

def events():
    c = pd.read_csv(B+'ca_all.csv').rename(columns={'div': 'dv'})
    c = c[c.kod.isin(pd.read_csv(B+'univ.csv').k)]
    c['f'] = c.apply(share_factor, axis=1)
    # price-adjustment part that is NOT a cash dividend: for share events use split; pure dividend rows -> 1
    shareev = (c.r != 0) | (c.b != 0)
    c['adj_nondiv'] = np.where(shareev, c.split, 1.0)
    # where a dividend is combined with a bonus the split contains both: remove the dividend part via gross
    c['econ'] = c.f / c.adj_nondiv          # economic share growth (bonus element stripped)
    c['ym'] = c.date.str[:4].astype(int)*100 + c.date.str[5:7].astype(int)
    c['dd'] = pd.to_datetime(c.date)
    f = pd.read_csv(B+'ev_flags.csv')[['date', 'kod', 'split', 'adj', 'jym']]
    c = c.merge(f, on=['date', 'kod', 'split'], how='left')
    c['adj'] = c.adj.fillna(1); c['jym'] = c.jym.fillna(c.ym)
    return c

def build():
    L = load_px(); c = events(); u = pd.read_csv(B+'univ.csv')
    L['me_dt'] = pd.to_datetime((L.ym*100+1).astype(str)) + pd.offsets.MonthEnd(0)
    out = []
    for k, g in L.groupby('k'):
        e = c[c.kod == k]
        sh0 = u.loc[u.k == k, 'sh'].iloc[0]
        g = g.copy()
        dts = g.me_dt.values
        A = np.ones(len(g)); F = np.ones(len(g)); E = np.ones(len(g))
        for _, r in e.iterrows():
            after = r.dd > dts           # event after month-end t -> applies to un-adjust
            if r.adj == 1: A[after] *= r.split     # only events already adjusted in the price series
            F[after] *= r.f; E[after] *= r.econ
        g['A'] = A; g['raw'] = g.p*A; g['shares'] = sh0/F; g['me'] = g.shares*g.raw
        g['econ'] = 1/E                  # economic share index, =1 today
        out.append(g)
    M = pd.concat(out)
    # ---- cross-check against balance-sheet paid-in capital (ps, 1e3 shares; nominal 1 TL)
    p = pd.read_csv(B+'panel_q.csv')
    p['ym'] = (p.q//10)*100 + (p.q % 10)*3
    p = p[p.ps > 0][['k', 'ym', 'ps']].sort_values(['k', 'ym'])
    p['ps'] = p.groupby('k').ps.transform(lambda s: s.rolling(3, center=True, min_periods=1).median())*1e3
    M = M.sort_values(['ym', 'k'])
    M = pd.merge_asof(M, p.rename(columns={'ym': 'qym'}).sort_values('qym'), left_on='ym', right_on='qym', by='k', direction='backward')
    M = M.sort_values(['k', 'ym'])
    rt = M.shares/M.ps
    bad = (~rt.between(0.8, 1.25)) & M.ps.notna()
    # flag only persistent mismatches (same quarter-end value mismatching and previous quarter too) -> missing CA event
    qbad = M[M.ym == M.qym].assign(b=bad[M.ym == M.qym])[['k', 'qym', 'b']]
    qbad['b2'] = qbad.b & qbad.groupby('k').b.shift(1, fill_value=False) | qbad.b & qbad.groupby('k').b.shift(-1, fill_value=False)
    M = M.merge(qbad[['k', 'qym', 'b2']], on=['k', 'qym'], how='left')
    M['flag'] = M.b2.fillna(False).astype(bool)
    M['shares_ca'] = M.shares
    M.loc[M.flag, 'shares'] = M.loc[M.flag, 'ps']
    M['me'] = M.shares*M.raw
    M = M.drop(columns=['b2'])
    M['ret'] = M.groupby('k').p.pct_change()
    # add back corporate actions NOT adjusted in the series (jump month), incl. unadjusted dividends
    un = c[c.adj == 0].groupby(['kod', 'jym']).split.prod().rename('corr').reset_index()
    un['jym'] = un.jym.astype(int)
    M = M.merge(un, left_on=['k', 'ym'], right_on=['kod', 'jym'], how='left').drop(columns=['kod', 'jym'])
    M['corr'] = M['corr'].fillna(1.0)
    M['ret'] = (1+M.ret)*M['corr'] - 1
    p0 = M.groupby('k').p.shift(1)
    M.loc[(M.p < 0.10) | (p0 < 0.10), 'ret'] = np.nan     # 2-decimal rounding of adjusted prices -> tick noise
    # require consecutive months for return
    M.loc[M.groupby('k').ym.diff().isin([1, 89]) == False, 'ret'] = np.nan
    # ---- 2008-2017: İş Yatırım daily data (4-decimal adjusted close, point-in-time market cap PD)
    #      replaces Fintables' 2-decimal adjusted prices (rounding noise for low adjusted prices)
    I = pd.read_csv(QMJ_ROOT + 'ext/isy_px_monthly.csv').sort_values(['k', 'ym'])
    I['ri'] = I.groupby('k').padj.pct_change()
    I.loc[I.groupby('k').ym.diff().isin([1, 89]) == False, 'ri'] = np.nan
    I.loc[I.groupby('k').padj.shift(1) < 0.005, 'ri'] = np.nan
    I = I[I.ym <= 201712]
    M = M[M.ym >= 200801]
    M = M.merge(I[['k', 'ym', 'ri', 'pd', 'n1', 's1', 'q1']].rename(columns={'n1': 'n1i', 's1': 's1i', 'q1': 'q1i'}), on=['k', 'ym'], how='outer')
    use = M.ym <= 201712
    M['src'] = np.where(use & M.ri.notna(), 'isy', 'fin')
    M.loc[use, 'ret'] = M.loc[use, 'ri']
    M.loc[use, 'me'] = M.loc[use, 'pd']
    for c in ['n1', 's1', 'q1']: M.loc[use, c] = M.loc[use, c+'i']
    M['flag'] = M.flag.fillna(False)
    M = M.drop(columns=['ri', 'pd', 'n1i', 's1i', 'q1i']).sort_values(['k', 'ym'])
    # economic share index: carry from the corporate-action chain (already on Fintables rows); fill gaps per firm
    M['econ'] = M.groupby('k').econ.transform(lambda s: s.bfill().ffill())
    # ---- kottan çıkan şirketler: Borsa İstanbul bülteni ham kapanış + KAP sermaye/temettü (kap/build_px.py)
    DL = pd.read_csv(QMJ_ROOT + 'ext/dl_px_monthly.csv').sort_values(['k', 'ym'])
    DL = DL[DL.ym >= 200801]
    DL['ret'] = DL.groupby('k').padj.pct_change()
    DL.loc[DL.groupby('k').ym.diff().isin([1, 89]) == False, 'ret'] = np.nan
    DL = DL.rename(columns={'pd': 'me'})[['k', 'ym', 'n1', 's1', 'q1', 'me', 'ret', 'econ']]
    DL['flag'] = False; DL['src'] = 'bul'
    M = M[~M.k.isin(DL.k.unique())]
    M = pd.concat([M, DL], ignore_index=True).sort_values(['k', 'ym'])
    # ---- İş Yatırım fiyatı olmayan hayatta kalanlar (ERBOS, ROYAL, GATEG): 2008-2017 bülten + KAP
    FL = pd.read_csv(QMJ_ROOT + 'ext/fill_px_monthly.csv').sort_values(['k', 'ym'])
    FL = FL[(FL.ym >= 200801) & (FL.ym <= 201712)]
    FL['ret'] = FL.groupby('k').padj.pct_change()
    FL.loc[FL.groupby('k').ym.diff().isin([1, 89]) == False, 'ret'] = np.nan
    FL = FL.rename(columns={'pd': 'me'})[['k', 'ym', 'n1', 's1', 'q1', 'me', 'ret', 'econ']]
    for k, g in FL.groupby('k'):                       # ekonomik pay endeksini 2018 Fintables serisine bağla
        nxt = M[(M.k == k) & (M.ym >= 201801) & M.econ.notna()].sort_values('ym')
        if len(nxt): FL.loc[g.index, 'econ'] = g.econ / g.econ.iloc[-1] * nxt.econ.iloc[0]
    FL['flag'] = False; FL['src'] = 'bul'
    have = set(zip(M.k[M.me.notna()], M.ym[M.me.notna()]))
    FL = FL[[(k, y) not in have for k, y in zip(FL.k, FL.ym)]]
    M = M[~M.set_index(['k', 'ym']).index.isin(list(zip(FL.k, FL.ym)))]
    M = pd.concat([M, FL], ignore_index=True).sort_values(['k', 'ym'])
    # ---- Kardemir: A, B, D sınıfları tek şirket. KRDMD satırında şirket toplam piyasa değeri; A ve B çıkarılır.
    #      İş PD = sınıf fiyatı x sınıf sermayesi (toplanır); Fintables ME = sınıf fiyatı x toplam sermaye (sınıf payıyla ağırlıklandırılır)
    KW = {'KRDMA': 240303646.1, 'KRDMB': 119470352.2, 'KRDMD': 780226001.64}; tot = sum(KW.values())
    kr = M[M.k.isin(KW)].copy()
    kr['me_part'] = np.where(kr.src == 'isy', kr.me, kr.me * kr.k.map(KW) / tot)
    me_tot = kr.groupby('ym').me_part.sum(min_count=3)
    d = M.k == 'KRDMD'
    M.loc[d, 'me'] = M.loc[d, 'ym'].map(me_tot).values
    M = M[~M.k.isin(['KRDMA', 'KRDMB'])]
    # ---- Adana Çimento (ADANA/ADBGR/ADNAC): sınıf pay adetleri bilinmediği için piyasa değeri güvenilir değil -> dışarıda
    M = M[M.k != 'ADNAC']
    # ---- tek aylık piyasa değeri hatası: getiriyle açıklanmayan >2.5x sıçrama ertesi ay geri dönüyorsa önceki ay x (1+getiri)
    M = M.sort_values(['k', 'ym']).reset_index(drop=True)
    for _ in range(2):
        g = M.groupby('k')
        dl = np.log(M.me) - np.log(g.me.shift(1)) - np.log1p(M.ret.fillna(0))
        dn = g.me.shift(-1).pipe(np.log) - np.log(M.me) - np.log1p(g.ret.shift(-1).fillna(0))
        bad = (dl.abs() > np.log(2.5)) & (dn.abs() > np.log(2.5)) & (np.sign(dl) != np.sign(dn))
        M.loc[bad, 'me'] = (g.me.shift(1) * (1 + M.ret.fillna(0)))[bad]
        print('ME hatası düzeltilen ay:', list(zip(M.k[bad], M.ym[bad])))
    return M

if __name__ == '__main__':
    M = build()
    M.drop(columns=['me_dt']).to_csv(B+'me_monthly.csv', index=False)
    print(M.shape, M.me.describe())
