"""kap_items -> panel_q biçiminde çeyreklik satırlar (TL 1e4, USD 1e3, ps 1e3 pay), TTM akımlar.
ak = amortisman + işletme sermayesi değişimi (nakit akış tablosundan; yoksa bilanço farkı: -dWC),
cx = -yatırım harcaması (nakit akış tablosundan), cu = (ak + cx) USD.
Yayın tarihi: eski şablonda dosya başlığındaki gerçek tarih; yeni şablonda temkinli gecikme (Q1/Q3 +60, Q2 +70, Q4 +75)."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import sys, re, numpy as np, pandas as pd
sys.path.insert(0, QMJ_ROOT + 'ext')
from isy2panel import usd_quarterly

BAL = ['ta', 'ac', 'lc', 'cash', 'stdebt', 'ltdebt', 'taxp', 'oz', 'toz', 'mi', 're1', 're2', 'ps', 'ppe', 'intg']
FLOW = ['c_sat', 'c_bk', 'c_pt', 'c_nk', 'c_nkt', 'c_fi', 'c_fe', 'c_dp', 'c_wc', 'c_capex', 'c_div']

def fixscale(r):
    """Birim etiketi hatalı dosyalar: ödenmiş sermaye firma medyanından 10^3/10^6 sapıyorsa tüm kalemleri düzelt."""
    r = r.copy()
    l = np.log10(r.ps.where(r.ps > 0))
    dev = (l.median() - l).round(0)
    f = np.where(dev.abs().isin([3, 6]), 10 ** dev, 1.0)
    for c in BAL + FLOW: r[c] = r[c] * f
    r['olcek_duz'] = f
    return r

def pub_date(r):
    if isinstance(r.yayin, str) and re.match(r'\d{2}\.\d{2}\.\d{4}', r.yayin.strip()):
        return pd.to_datetime(r.yayin.strip()[:10], format='%d.%m.%Y')
    pe = pd.Timestamp(year=int(r.y), month=int(r.qq) * 3, day=1) + pd.offsets.MonthEnd(0)
    return pe + pd.Timedelta(days={1: 60, 2: 70, 3: 60, 4: 75}[int(r.qq)])

def firm_panel(d, usd):
    """d: tek şirketin kap_items satırları (y, qq, kaynak, yayin, BAL, FLOW)."""
    d = d.copy()
    pri = {'kap_mt': 0, 'kap_new': 0, 'kap_pdf': 0, 'kap_mt_onceki': 1, 'kap_mt_onceki_akim': 1}
    d['pri'] = d.kaynak.map(pri)
    d['pbd'] = [pub_date(r) for r in d.itertuples()]
    # aynı çeyrek birden çok dosya: önce asıl kaynak, sonra en geç yayın (düzeltilmiş tablo); onceki satırları yalnız boşluk doldurur
    d = d.sort_values(['y', 'qq', 'pri', 'pbd'], ascending=[True, True, True, False])
    g = d.groupby(['y', 'qq'])
    a = g.first()                                     # ilk geçerli değer (pri, sonra en geç yayın)
    a['pbd'] = g.pbd.first()
    # 2008 onceki: bilanço satırı (Q4) ve 2008Q1 akımları; yayın = 2009Q1 dosyası tarihi
    a = a.reset_index()
    a['qi'] = a.y * 4 + a.qq - 1
    a = a.set_index('qi').reindex(range(a.qi.min(), a.qi.max() + 1))
    a['y'] = a.index // 4; a['qq'] = a.index % 4 + 1
    for c in ['c_div']:                                # nakit akış varsa temettü satırı yoksa 0
        a[c] = a[c].where(a[c].notna() | a.c_dp.isna(), 0)
    for c in FLOW:
        prev = a[c].shift(1).where(a.qq > 1, 0.0)
        a['q_' + c] = a[c] - prev
    wc_bs = (a.ac - a.cash.fillna(0)) - (a.lc - a.stdebt.fillna(0) - a.taxp.fillna(0))
    a['q_ak'] = a.q_c_dp + a.q_c_wc
    alt = a.q_c_dp - wc_bs.diff()
    a['ak_bs'] = a.q_ak.isna() & alt.notna()
    a['q_ak'] = a.q_ak.fillna(alt)
    a['q_eb'] = a.q_c_pt - a.q_c_fi.fillna(0) - a.q_c_fe.fillna(0)
    a = a.join(usd, how='left')
    # TTM: 4 çeyreklik toplam; çeyrek eksikse (yarıyıllık raporlayan / eksik dosya) YTD özdeşliği:
    #   Q4: TTM = yıllık;  diğer: TTM = YTD_t + yıllık(y-1) - YTD_(t-4)
    a['c_eb'] = a.c_pt - a.c_fi.fillna(0) - a.c_fe.fillna(0)
    a['c_nkx'] = a.c_nk.fillna(a.c_nkt)
    wq4 = wc_bs.where(a.qq == 4).shift(1).ffill()                     # önceki yıl sonu işletme sermayesi
    a['c_ak'] = (a.c_dp + a.c_wc).fillna(a.c_dp - (wc_bs - wq4))
    def ttm2(ytd, q):
        base = q.rolling(4, min_periods=4).sum()
        fy_prev = pd.Series([ytd.shift(int(k)).iloc[i] if k > 0 else np.nan for i, k in enumerate(a.qq.values)], index=ytd.index)
        alt = np.where(a.qq == 4, ytd, ytd + fy_prev - ytd.shift(4))
        return base.fillna(pd.Series(alt, index=ytd.index))
    usd4 = a.usd.rolling(4, min_periods=1).mean()
    o = pd.DataFrame({'y': a.y, 'qq': a.qq})
    T = {}
    T['sat'] = ttm2(a.c_sat, a.q_c_sat); T['bk'] = ttm2(a.c_bk, a.q_c_bk); T['nk'] = ttm2(a.c_nkx, a.q_c_nk.fillna(a.q_c_nkt))
    T['pt'] = ttm2(a.c_pt, a.q_c_pt); T['eb'] = ttm2(a.c_eb, a.q_eb); T['ak'] = ttm2(a.c_ak, a.q_ak); T['cx'] = ttm2(a.c_capex, a.q_c_capex)
    for c in ['sat', 'bk', 'nk', 'pt', 'eb', 'ak', 'cx']: o[c] = T[c] / 1e4
    qu = lambda x: x.rolling(4, min_periods=4).sum()
    o['su'] = qu(a.q_c_sat / a.usd).fillna(T['sat'] / usd4) / 1e3
    o['bu'] = qu(a.q_c_bk / a.usd).fillna(T['bk'] / usd4) / 1e3
    o['nu'] = qu(a.q_c_nk.fillna(a.q_c_nkt) / a.usd).fillna(T['nk'] / usd4) / 1e3
    o['cu'] = qu((a.q_ak + a.q_c_capex) / a.usd).fillna((T['ak'] + T['cx']) / usd4) / 1e3
    o['nq'] = a.q_c_nk.fillna(a.q_c_nkt) / 1e4
    o['ta'] = a.ta / 1e4; o['oz'] = a.oz.fillna(a.toz) / 1e4; o['mi'] = a.mi / 1e4
    o['ac'] = a.ac / 1e4; o['lc'] = a.lc / 1e4
    o['fb'] = (a.stdebt.fillna(0) + a.ltdebt.fillna(0)) / 1e4
    o['wa'] = (-a.cash.fillna(0) + a.stdebt.fillna(0) + a.taxp.fillna(0)) / 1e4
    o['re'] = (a.re1.fillna(0) + a.re2.fillna(0)) / 1e4
    o['ps'] = a.ps / 1e3
    o['div'] = a.q_c_div
    o['pb'] = a.pbd.dt.strftime('%Y%m%d').astype(float)
    o['ak_bs'] = a.ak_bs
    o = o[a.ta.notna().values]
    o['q'] = o.y * 10 + o.qq
    return o
