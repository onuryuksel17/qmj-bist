"""KAP uzun tabloları (eski MT + yeni HTML şablon) -> her (kod, yıl, çeyrek) için standart kalemler.
Bilanço kalemleri dönem sonu; gelir ve nakit akış kalemleri yıl başından kümülatif (YTD), TL.
Çıktı: kap_items.parquet (kod, y, qq, kaynak, yayin, tur, ta, ac, lc, cash, stdebt, ltdebt, taxp, oz, toz, mi, re1, re2, ps, ppe, intg,
        c_sat, c_bk, c_pt, c_nk, c_nkt, c_fi, c_fe, c_dp, c_wc, c_capex, c_div)
Ayrıca 2009Q1 dosyalarının 'önceki dönem' sütunundan 2008 yıl sonu bilançosu ve 2008Q1 gelir/nakit akış (YTD) satırları üretilir."""
import re, sys
import numpy as np, pandas as pd

def norm(s):
    s = re.sub(r'\s+', ' ', str(s)).strip()
    s = re.sub(r'^[\-–]+\s*', '', s)            # baştaki "- " alt kalem işareti
    return s

def tr_upper(s):
    return s.replace('i', 'İ').replace('ı', 'I').upper()

def first(d, rx, col, after=None, before=None):
    x = d
    if after is not None: x = x[x.sira > after]
    if before is not None: x = x[x.sira < before]
    m = x[x.k.str.contains(rx, regex=True)]
    m = m[m[col].notna()]
    return m[col].iloc[0] if len(m) else np.nan

def rowpos(d, rx):
    m = d[d.k.str.contains(rx, regex=True)]
    return m.sira.iloc[0] if len(m) else None

def extract(bil, gel, nak, col):
    o = {}
    U = lambda d: d.assign(K=d.k.map(tr_upper))
    o['ta'] = first(bil, r'^TOPLAM VARLIKLAR$|^AKTİF TOPLAMI$|^VARLIKLAR TOPLAMI$', col)
    o['ac'] = first(bil, r'^(TOPLAM )?DÖNEN VARLIKLAR$', col)
    o['lc'] = first(bil, r'^(TOPLAM )?KISA VADELİ YÜKÜMLÜLÜKLER$', col)
    o['cash'] = first(bil, r'^Nakit ve (Nakit )?Benzerleri$', col)
    pk = rowpos(bil, r'^(TOPLAM )?KISA VADELİ YÜKÜMLÜLÜKLER$|^KISA VADELİ YÜKÜMLÜLÜKLER$')
    pu = rowpos(bil, r'^(TOPLAM )?UZUN VADELİ YÜKÜMLÜLÜKLER$')
    po = rowpos(bil, r'^Ö ?Z ?K ?A ?Y ?N ?A ?K ?L ?A ?R$|^TOPLAM ÖZKAYNAKLAR$|^ÖZKAYNAKLAR$')
    # yeni şablonda başlık satırları ('KISA VADELİ YÜKÜMLÜLÜKLER') değer taşımadığı için yalnız 'TOPLAM ...' satırı bulunur;
    # bu durumda kısa vade bloğu = UZUN VADELİ toplamından önceki borçlanma satırları
    def debt(lo, hi):
        x = bil
        if lo is not None: x = x[x.sira > lo]
        if hi is not None: x = x[x.sira < hi]
        top = x[x.k.str.match(r'^(Kısa Vadeli |Uzun Vadeli )?(Borçlanmalar|Finansal Borçlar)$|^Uzun Vadeli (Borçlanmaların|Finansal Borçların) Kısa Vadeli Kısımları( \(net\))?$|^Diğer Finansal Yükümlülükler$')]
        return top[col].sum(min_count=1)
    if 'TOPLAM KISA VADELİ YÜKÜMLÜLÜKLER' in set(bil.k):            # yeni şablon: toplam satırı bloğun sonunda
        tk = rowpos(bil, r'^TOPLAM KISA VADELİ YÜKÜMLÜLÜKLER$'); tu = rowpos(bil, r'^TOPLAM UZUN VADELİ YÜKÜMLÜLÜKLER$')
        o['stdebt'] = debt(rowpos(bil, r'^TOPLAM VARLIKLAR$'), tk); o['ltdebt'] = debt(tk, tu)
        o['taxp'] = first(bil, r'^Dönem Karı Vergi Yükümlülüğü$', col, after=rowpos(bil, r'^TOPLAM VARLIKLAR$'), before=tk)
    else:
        o['stdebt'] = debt(pk, pu); o['ltdebt'] = debt(pu, po)
        o['taxp'] = first(bil, r'^Dönem Karı Vergi Yükümlülüğü$', col, after=pk, before=pu)
    o['oz'] = first(bil, r'^ANA ORTAKLIĞA AİT ÖZKAYNAKLAR$|^Ana Ortaklığa Ait Özkaynaklar$', col)
    o['toz'] = first(bil, r'^Ö ?Z ?K ?A ?Y ?N ?A ?K ?L ?A ?R$|^TOPLAM ÖZKAYNAKLAR$', col)
    pana = rowpos(bil, r'^ANA ORTAKLIĞA AİT ÖZKAYNAKLAR$|^Ana Ortaklığa Ait Özkaynaklar$')
    o['mi'] = first(bil, r'^AZINLIK PAYLARI$|^KONTROL GÜCÜ OLMAYAN PAYLAR$|^Kontrol Gücü Olmayan Paylar$|^Azınlık Payları$', col,
                    after=pana if pana is not None else po)
    o['re1'] = first(bil, r'^Geçmiş Yıllar (Kar|Karları)', col)
    o['re2'] = first(bil, r'^Net Dönem (Karı|Kar)', col)
    o['ps'] = first(bil, r'^Ödenmiş Sermaye$|^Sermaye$', col)
    o['ppe'] = first(bil, r'^Maddi Duran Varlıklar$', col)
    o['intg'] = first(bil, r'^Maddi Olmayan Duran Varlıklar$', col)
    # gelir tablosu (YTD)
    o['c_sat'] = first(gel, r'^(Satış Gelirleri|Hasılat|Satışlar|Net Satışlar)$', col)
    o['c_bk'] = first(gel, r'^BRÜT KAR', col)
    if np.isnan(o['c_bk']): o['c_bk'] = first(gel, r'^Ticari Faaliyetlerden Brüt Kar|^TİCARİ FAALİYETLERDEN BRÜT KAR', col)
    o['c_pt'] = first(gel, r'^SÜRDÜRÜLEN FAALİYETLER VERGİ ÖNCESİ', col)
    o['c_nkt'] = first(gel, r'^DÖNEM KARI', col)
    pdag = rowpos(gel, r'^Dönem Kar(ı|ının).*Dağılımı')
    o['c_nk'] = first(gel, r'^Ana Ortaklık Payları$', col, after=pdag) if pdag is not None else first(gel, r'^Ana Ortaklık Payları$', col)
    o['c_fi'] = first(gel, r'^(Esas Faaliyet Dışı Finansal Gelirler|Finansman Gelirleri|Finansal Gelirler|Finansman Geliri)( \(\+\))?$', col)
    o['c_fe'] = first(gel, r'^(Esas Faaliyet Dışı Finansal Giderler|Finansman Giderleri|Finansal Giderler)( \(-\))?$', col)
    # nakit akış (YTD)
    o['c_dp'] = first(nak, r'(?i)amortisman', col)
    o['c_wc'] = first(nak, r'^İşletme Sermayesinde Gerçekleşen Değişimler$|^İşletme sermayesinde gerçekleşen değişimler$|^İşletme sermayesindeki net değişim$', col)
    par = nak[nak.k.str.match(r'(?i)^maddi ve maddi olmayan duran varlık(ların)? (alım|satın)')]
    par = par[par[col].notna()]
    if len(par) and par[col].iloc[0] != 0:
        cap = par[col].iloc[0]
    else:
        sub = nak[nak.k.str.contains(r'(?i)(maddi|varlık).*(alım|satın al)|satın alınan (maddi|maddi olmayan)', regex=True)
                  & ~nak.k.str.contains(r'(?i)satış|diğer uzun vadeli|bağlı ortaklık|iştirak|finansal|yatırım amaçlı|uçak|avans|ön ödeme|maddi ve maddi', regex=True)]
        cap = sub[col].sum(min_count=1)
    o['c_capex'] = -abs(cap) if pd.notna(cap) else np.nan
    dv = nak[nak.k.str.contains(r'(?i)(temettü|kar payı|kâr payı)', regex=True)
             & nak.k.str.contains(r'(?i)ödenen|ödeme|dağıtılan|ödenmiş', regex=True)
             & ~nak.k.str.contains(r'(?i)kontrol dışı|kontrol gücü olmayan|azınlık|ana ortaklık dışı|alınan|tahsil|gelir', regex=True)]
    o['c_div'] = dv[col].abs().sum(min_count=1)
    return o

QQ = {'3 Aylık': 1, '6 Aylık': 2, '9 Aylık': 3, 'Yıllık': 4}

def run_mt(A):
    A = A.copy(); A['k'] = A.kalem.map(norm)
    A['qq'] = A.donem.map(QQ)
    out = []
    for (dosya,), d in A.groupby(['dosya']):
        d = d.sort_values('sira')
        bil = d[d.bolum == 'bil']; gel = d[d.bolum.isin(['gel', 'kap'])]; nak = d[d.bolum == 'nak']
        r = d.iloc[0]
        if pd.isna(r.qq) or pd.isna(r.yil): continue
        base = dict(kod=r.kod, y=int(r.yil), qq=int(r.qq), kaynak='kap_mt', yayin=r.yayin, tur=r.tur, dosya=dosya)
        out.append({**base, **extract(bil, gel, nak, 'cari')})
        if int(r.yil) == 2009 and int(r.qq) == 1:          # 2008 yıl sonu bilanço + 2008Q1 gelir/nakit akış
            pb = extract(bil, gel, nak, 'onceki')
            b08 = {k: v for k, v in pb.items() if not k.startswith('c_')}
            out.append({**base, 'y': 2008, 'qq': 4, 'kaynak': 'kap_mt_onceki', 'yayin': '', **b08})
            f08 = {k: v for k, v in pb.items() if k.startswith('c_')}
            out.append({**base, 'y': 2008, 'qq': 1, 'kaynak': 'kap_mt_onceki_akim', 'yayin': '', **f08})
    return pd.DataFrame(out)

def run_new(B):
    B = B.copy(); B['k'] = B.kalem.map(norm)
    out = []
    for (kodlar, bild, y, q), d in B.groupby(['kodlar', 'bildirim', 'yil', 'ceyrek']):
        d = d.sort_values('sira')
        bil = d[d.bolum == 'bil']; gel = d[d.bolum == 'gel']; nak = d[d.bolum == 'nak']
        base = dict(kod=kodlar, y=int(y), qq=int(q), kaynak='kap_new', yayin='', tur=d.tur.iloc[0], dosya=f'{kodlar}_{bild}', bildirim=bild)
        out.append({**base, **extract(bil, gel, nak, 'cari')})
    return pd.DataFrame(out)

if __name__ == '__main__':
    a, b, o = sys.argv[1], sys.argv[2], sys.argv[3]
    M = run_mt(pd.read_parquet(a)); N = run_new(pd.read_parquet(b))
    R = pd.concat([M, N], ignore_index=True)
    R.to_parquet(o, index=False); print(R.shape); print(R.notna().mean().round(2).to_string())
