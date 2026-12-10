import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..', '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd,sys
U=pd.read_csv(QMJ_ROOT + 'bt_long/univ.csv').k.tolist()
B='hisse_finansal_tablolari_bilanco_kalemleri'; G='hisse_finansal_tablolari_gelir_tablosu_kalemleri'; N='hisse_finansal_tablolari_nakit_akis_tablosu_kalemleri'
inc=[('sat',"kalem='Satış Gelirleri'",'try_ttm',4),('bk',"kalem='Brüt Kar (Zarar)'",'try_ttm',4),('nk',"kalem='Ana Ortaklık Payları'",'try_ttm',4),
     ('eb',"kalem='Finansman Geliri (Gideri) Öncesi Faaliyet Karı (Zararı)'",'try_ttm',4),('pt',"kalem='Sürdürülen Faaliyetler Vergi Öncesi Karı (Zararı)'",'try_ttm',4),
     ('su',"kalem='Satış Gelirleri'",'usd_ttm',3),('bu',"kalem='Brüt Kar (Zarar)'",'usd_ttm',3),('nu',"kalem='Ana Ortaklık Payları'",'usd_ttm',3),
     ('nq',"kalem='Ana Ortaklık Payları'",'try_ceyreklik',4)]
cf=[('dp',"kalem='Amortisman ve İtfa Gideri İle İlgili Düzeltmeler'",'try_ttm',4),('wc',"kalem='İşletme Sermayesinde Gerçekleşen Değişimler'",'try_ttm',4),
    ('cx',"kalem='Maddi ve Maddi Olmayan Duran Varlıkların Alımından Kaynaklanan Nakit Çıkışları'",'try_ttm',4),
    ('du',"kalem='Amortisman ve İtfa Gideri İle İlgili Düzeltmeler'",'usd_ttm',3),('wu',"kalem='İşletme Sermayesinde Gerçekleşen Değişimler'",'usd_ttm',3),
    ('cu',"kalem='Maddi ve Maddi Olmayan Duran Varlıkların Alımından Kaynaklanan Nakit Çıkışları'",'usd_ttm',3)]
bal=[('ta',"kalem='Toplam Varlıklar'"),('oz',"kalem='Ana Ortaklığa Ait Özkaynaklar'"),('te',"kalem='Toplam Özkaynaklar'"),('mi',"kalem='Azınlık Payları'"),
     ('ac',"kalem='Toplam Dönen Varlıklar'"),('lc',"kalem='Toplam Kısa Vadeli Yükümlülükler'"),('ch',"kalem='Nakit ve Nakit Benzerleri'"),
     ('fb',"kalem='Finansal Borçlar'"),('dl',"kalem='Finansal Borçlar' AND b.satir_no<t.s2"),('tx',"kalem='Dönem Karı Vergi Yükümlülüğü'"),
     ('gy',"kalem='Geçmiş Yıllar Kar/Zararları'"),('dn',"kalem='Dönem Net Kar/Zararı'"),('ps',"kalem='Ödenmiş Sermaye'")]
def build(codes,y0=2016,y1=2026):
    L="("+",".join(f"'{c}'" for c in codes)+")"
    W=f"hisse_senedi_kodu IN {L} AND yil>={y0} AND yil<={y1}"
    gi=", ".join(f"ROUND(SUM(CASE WHEN {c} THEN {col} END)/1e{u}) {n}" for n,c,col,u in inc)
    ci=", ".join(f"ROUND(SUM(CASE WHEN {c} THEN {col} END)/1e{u}) {n}" for n,c,col,u in cf)
    bi=", ".join(f"ROUND(SUM(CASE WHEN {c} THEN try_donemsel END)/1e{3 if n=='ps' else 4}) {n}" for n,c in bal)
    inner=(f"SELECT f.hisse_senedi_kodu k, f.yil y, f.ay a, EXTRACT(YEAR FROM f.yayinlanma_tarihi_utc)*10000+EXTRACT(MONTH FROM f.yayinlanma_tarihi_utc)*100+EXTRACT(DAY FROM f.yayinlanma_tarihi_utc) pb, "
           + ", ".join(n for n,*_ in inc)+", "+", ".join(n for n,*_ in cf)+", "+", ".join(n for n,_ in bal)+
           f" FROM hisse_finansal_tablolari f"
           f" LEFT JOIN (SELECT hisse_senedi_kodu k1, yil y1, ay a1, {gi} FROM {G} WHERE {W} GROUP BY 1,2,3) g ON g.k1=f.hisse_senedi_kodu AND g.y1=f.yil AND g.a1=f.ay"
           f" LEFT JOIN (SELECT hisse_senedi_kodu k2, yil y2, ay a2, {ci} FROM {N} WHERE {W} GROUP BY 1,2,3) c ON c.k2=f.hisse_senedi_kodu AND c.y2=f.yil AND c.a2=f.ay"
           f" LEFT JOIN (SELECT b.hisse_senedi_kodu k3, b.yil y3, b.ay a3, {bi} FROM {B} b LEFT JOIN (SELECT hisse_senedi_kodu k4, yil y4, ay a4, satir_no s2 FROM {B} WHERE kalem='Toplam Kısa Vadeli Yükümlülükler' AND {W}) t ON t.k4=b.hisse_senedi_kodu AND t.y4=b.yil AND t.a4=b.ay WHERE b.{W.replace(' AND yil',' AND b.yil')} GROUP BY 1,2,3) l ON l.k3=f.hisse_senedi_kodu AND l.y3=f.yil AND l.a3=f.ay"
           f" WHERE f.finansal_tablo_sablonu='default' AND f.{W.replace(' AND yil',' AND f.yil')}")
    names=['pb']+[n for n,*_ in inc]+[n for n,*_ in cf]+[n for n,_ in bal]
    outer=", ".join(f"MAX(CASE WHEN a={a} THEN {n} END) {n}{q}" for q,a in [(1,3),(2,6),(3,9),(4,12)] for n in names)
    return f"SELECT k, y, {outer} FROM ({inner}) x GROUP BY 1,2 ORDER BY 1,2 LIMIT 300"
if __name__=='__main__':
    i,n=int(sys.argv[1]),int(sys.argv[2])
    codes=U[i*n:(i+1)*n]; s=build(codes); print(len(s),codes[0],codes[-1],file=sys.stderr); print(s)
