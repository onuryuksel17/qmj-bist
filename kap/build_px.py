"""Bülten ham kapanışları + KAP ödenmiş sermaye/ödenen temettü -> düzeltilmiş günlük getiri, piyasa değeri,
ve İş Yatırım çıktılarıyla aynı biçimde aylık (isy_px_monthly) ve çeyreklik korelasyon (isy_corrq) istatistikleri.

Kurumsal işlem düzeltmesi:
- Çeyrekten çeyreğe ödenmiş sermaye oranı R = ps_q / ps_(q-1). |R-1| > %1 ise olay günü aranır:
  pencere = önceki çeyrek sonu+1 .. çeyrek sonu+75 gün; R>1 ise en düşük ham günlük oran, R<1 ise en yüksek.
  g*R ~ 1 (0.8-1.25) -> bedelsiz/bölünme: düzeltilmiş getiri = g*R - 1.
  aksi halde (R>1) bedelli kabul (1 TL nominalden): düzeltilmiş getiri = (P_t*R - (R-1)) / P_(t-1) - 1.
- Temettü: KAP nakit akış 'ödenen temettüler' (YTD) farkından çeyreklik tutar; pay başına temettü / P_(t-1),
  çeyrek içinde sermaye olayı olmayan en düşük ham oranlı günün getirisine eklenir.
- Pay adedi = ödenmiş sermaye (1 TL nominal; İş Yatırım PD = fiyat x SERMAYE ile birebir), olay gününden itibaren yeni sermaye.
"""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import sys, json, numpy as np, pandas as pd

def quarter_end(y, q): return pd.Timestamp(year=int(y), month=int(q) * 3, day=1) + pd.offsets.MonthEnd(0)

def build_firm(px, items, codes_label):
    """px: k,t,close (tek şirket, kod zinciri birleşik, tarih sıralı). items: y,qq,ps,c_div (aynı şirket)."""
    px = px.sort_values('t').drop_duplicates('t').reset_index(drop=True)
    px = px[px.close > 0].reset_index(drop=True)
    px['g'] = px.close / px.close.shift(1)
    px['r'] = px.g - 1
    px['ev'] = ''
    it = items.dropna(subset=['ps']).sort_values(['y', 'qq']).drop_duplicates(['y', 'qq'], keep='last')
    it['qe'] = [quarter_end(y, q) for y, q in zip(it.y, it.qq)]
    it = it.reset_index(drop=True)
    shares = pd.Series(np.nan, index=px.index)
    used = set()
    log = []
    if len(it):
        # başlangıç: ilk bilinen sermaye, ilk çeyrek sonundan önceki günlere de uygulanır
        cur = it.ps.iloc[0]; shares[:] = np.nan
        change_days = []
        for j in range(1, len(it)):
            R = it.ps.iloc[j] / it.ps.iloc[j - 1]
            if not np.isfinite(R) or abs(R - 1) < 0.01: continue
            lo = it.qe.iloc[j - 1]; hi = it.qe.iloc[j] + pd.Timedelta(days=75)
            w = px[(px.t > lo) & (px.t <= hi) & px.g.notna()]
            w = w[~w.index.isin(used)]
            # tescil bilanço tarihinden sonra kalabilir: bir çeyrek geriye de bak; birden çok büyük düşüş (çok adımlı bedelsiz)
            w2 = px[(px.t > lo - pd.offsets.QuarterEnd(1)) & (px.t <= hi) & px.g.notna()]
            w2 = w2[~w2.index.isin(used)]
            if R > 1.3:
                big = w2[w2.g < 0.78]
                if len(big) >= 1 and big.g.prod() * R >= 0.8:
                    if big.g.prod() * R <= 1.25:          # sermaye artışının tamamı bu düşüşlerle açıklanıyor
                        fe = (R * big.g.prod()) ** (1 / len(big)); Rrem = 1.0
                    else:                                   # düşüşler bedelsiz kısmı; kalan kısım ayrıca (bedelli vb.)
                        fe = 1.0; Rrem = R * big.g.prod()
                    for i in big.index:
                        px.at[i, 'r'] = fe - 1; px.at[i, 'ev'] = f'bedelsiz R={(fe / px.at[i, "g"]):.3f}'; used.add(i)
                        log.append((codes_label, str(px.at[i, 't'].date()), round(fe / px.at[i, 'g'], 4), round(px.at[i, 'g'], 4), px.at[i, 'ev']))
                    change_days.append((big.t.iloc[0], it.ps.iloc[j]))
                    if abs(Rrem - 1) < 0.05: continue
                    R = Rrem
                    w = w[~w.index.isin(used)]
            if w.empty: change_days.append((it.qe.iloc[j], it.ps.iloc[j])); continue
            i = w.g.idxmin() if R > 1 else w.g.idxmax()
            g = px.at[i, 'g']; P0 = px.at[i - 1, 'close']; P1 = px.at[i, 'close']
            if 0.8 <= g * R <= 1.25:
                px.at[i, 'r'] = g * R - 1; px.at[i, 'ev'] = f'bedelsiz R={R:.3f}'
            elif R > 1:
                px.at[i, 'r'] = (P1 * R - (R - 1)) / P0 - 1; px.at[i, 'ev'] = f'bedelli R={R:.3f}'
            else:
                px.at[i, 'r'] = g * R - 1; px.at[i, 'ev'] = f'azaltim R={R:.3f}'
            used.add(i)
            if not change_days or change_days[-1][1] != it.ps.iloc[j]: change_days.append((px.at[i, 't'], it.ps.iloc[j]))
            log.append((codes_label, str(px.at[i, 't'].date()), round(R, 4), round(g, 4), px.at[i, 'ev']))
        # pay adedi serisi
        s = pd.Series(np.nan, index=px.t)
        s.iloc[0] = it.ps.iloc[0]
        for d, v in change_days:
            if d in s.index: s.loc[d] = v
            else:
                nxt = s.index[s.index > d]
                if len(nxt): s.loc[nxt[0]] = v
        shares = s.ffill().values
        # temettü
        it['div_q'] = it.c_div.where(it.qq == 1, it.c_div - it.c_div.shift(1))
        it.loc[(it.qq > 1) & (it.qq.shift(1) != it.qq - 1), 'div_q'] = np.nan
        for j in range(len(it)):
            dq = it.div_q.iloc[j]
            if not (np.isfinite(dq) and dq > 0): continue
            lo = it.qe.iloc[j] - pd.offsets.QuarterEnd(1); hi = it.qe.iloc[j]
            w = px[(px.t > lo) & (px.t <= hi) & px.g.notna() & (px.ev == '')]
            if w.empty: continue
            i = w.g.idxmin()
            sh = shares[i - 1] if i > 0 else shares[i]
            if not (np.isfinite(sh) and sh > 0): continue
            y = dq / sh / px.at[i - 1, 'close']
            if y > 0.5: continue                                    # şüpheli (azınlık temettüsü/birim hatası)
            px.at[i, 'r'] = px.at[i, 'r'] + y; px.at[i, 'ev'] = f'temettü {y:.4f}'
    px['sh'] = shares
    px['me'] = px.close * px.sh
    px['lr'] = np.log1p(px.r)
    px['padj'] = np.exp(px.lr.fillna(0).cumsum()) * px.close.iloc[0]
    return px, log

def monthly(px, k):
    px = px.copy(); px['ym'] = px.t.dt.year * 100 + px.t.dt.month
    g = px.groupby('ym')
    M = pd.DataFrame({'n1': g.lr.count(), 's1': g.lr.sum(), 'q1': (px.lr ** 2).groupby(px.ym).sum(),
                      'padj': g.padj.last(), 'raw': g.close.last(), 'pd': g.me.last(), 'sermaye': g.sh.last(), 'last': g.t.last()}).reset_index()
    M['k'] = k
    return M

def corrq(px, xu, k):
    d = px.merge(xu, on='t', how='inner').sort_values('t')
    d['x3'] = np.log(d.padj).diff(3); d['y3'] = np.log(d.xu).diff(3)
    d['qi'] = d.t.dt.year * 4 + (d.t.dt.month - 1) // 3
    e = d.dropna(subset=['x3', 'y3'])
    Q = e.groupby('qi').agg(n=('x3', 'size'), sx=('x3', 'sum'), sy=('y3', 'sum'))
    Q['xx'] = (e.x3 ** 2).groupby(e.qi).sum(); Q['yy'] = (e.y3 ** 2).groupby(e.qi).sum(); Q['xy'] = (e.x3 * e.y3).groupby(e.qi).sum()
    Q = Q.reset_index(); Q['k'] = k
    return Q

def xu100():
    a = pd.DataFrame(json.load(open(QMJ_ROOT + 'isy/px/THYAO.json'))['value'])
    b = pd.DataFrame(json.load(open(QMJ_ROOT + 'isy/px2/THYAO_2018_2022.json'))['value'])
    x = pd.concat([a, b])
    x['t'] = pd.to_datetime(x.HGDG_TARIH, format='%d-%m-%Y')
    x = x.sort_values('t').drop_duplicates('t')[['t', 'END_DEGER']].rename(columns={'END_DEGER': 'xu'})
    return x[x.xu > 0]
