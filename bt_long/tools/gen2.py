import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..', '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import pandas as pd,sys,json
U=pd.read_csv(QMJ_ROOT + 'bt_long/univ.csv').k.tolist()
hc=dict(pd.read_csv(QMJ_ROOT + 'bt_long/hcount.csv').values)
B='hisse_finansal_tablolari_bilanco_kalemleri'; G='hisse_finansal_tablolari_gelir_tablosu_kalemleri'; N='hisse_finansal_tablolari_nakit_akis_tablosu_kalemleri'
def K(*ks): return "kalem IN ("+",".join(f"'{k}'" for k in ks)+")"
inc=[('sat',K('Satış Gelirleri'),'try_ttm',4),('bk',K('Brüt Kar (Zarar)'),'try_ttm',4),('nk',K('Ana Ortaklık Payları'),'try_ttm',4),
     ('eb',K('Finansman Geliri (Gideri) Öncesi Faaliyet Karı (Zararı)'),'try_ttm',4),('pt',K('Sürdürülen Faaliyetler Vergi Öncesi Karı (Zararı)'),'try_ttm',4),
     ('su',K('Satış Gelirleri'),'usd_ttm',3),('bu',K('Brüt Kar (Zarar)'),'usd_ttm',3),('nu',K('Ana Ortaklık Payları'),'usd_ttm',3),
     ('nq',K('Ana Ortaklık Payları'),'try_ceyreklik',4)]
DP='Amortisman ve İtfa Gideri İle İlgili Düzeltmeler'; WC='İşletme Sermayesinde Gerçekleşen Değişimler'; CX='Maddi ve Maddi Olmayan Duran Varlıkların Alımından Kaynaklanan Nakit Çıkışları'
cf=[('ak',K(DP,WC),'try_ttm',4),('cx',K(CX),'try_ttm',4),('cu',K(DP,WC,CX),'usd_ttm',3)]
bal=[('ta',K('Toplam Varlıklar'),1),('oz',K('Ana Ortaklığa Ait Özkaynaklar'),1),('mi',K('Azınlık Payları'),1),
     ('ac',K('Toplam Dönen Varlıklar'),1),('lc',K('Toplam Kısa Vadeli Yükümlülükler'),1),('fb',K('Finansal Borçlar'),1),
     ('wa',None,None),('re',K('Geçmiş Yıllar Kar/Zararları','Dönem Net Kar/Zararı'),1),('ps',K('Ödenmiş Sermaye'),1)]
def bexpr(n,c):
    if n=='wa': return ("ROUND(SUM(CASE WHEN kalem='Nakit ve Nakit Benzerleri' THEN 0-try_donemsel WHEN kalem='Dönem Karı Vergi Yükümlülüğü' THEN try_donemsel "
                        "WHEN kalem='Finansal Borçlar' AND b.satir_no<t.s2 THEN try_donemsel END)/1e4) wa")
    return f"ROUND(SUM(CASE WHEN {c} THEN try_donemsel END)/1e{3 if n=='ps' else 4}) {n}"
names=['pb']+[n for n,*_ in inc]+[n for n,*_ in cf]+[n for n,*_ in bal]
def build(codes,y0=2016,y1=2026):
    L="("+",".join(f"'{c}'" for c in codes)+")"
    W=f"hisse_senedi_kodu IN {L} AND yil>={y0} AND yil<={y1}"
    gi=", ".join(f"ROUND(SUM(CASE WHEN {c} THEN {col} END)/1e{u}) {n}" for n,c,col,u in inc)
    ci=", ".join(f"ROUND(SUM(CASE WHEN {c} THEN {col} END)/1e{u}) {n}" for n,c,col,u in cf)
    bi=", ".join(bexpr(n,c) for n,c,_ in bal)
    inner=(f"SELECT f.hisse_senedi_kodu k, f.yil y, f.ay a, EXTRACT(YEAR FROM f.yayinlanma_tarihi_utc)*10000+EXTRACT(MONTH FROM f.yayinlanma_tarihi_utc)*100+EXTRACT(DAY FROM f.yayinlanma_tarihi_utc) pb, "
           + ", ".join(names[1:])+
           f" FROM hisse_finansal_tablolari f"
           f" LEFT JOIN (SELECT hisse_senedi_kodu k1, yil y1, ay a1, {gi} FROM {G} WHERE {W} GROUP BY 1,2,3) g ON g.k1=f.hisse_senedi_kodu AND g.y1=f.yil AND g.a1=f.ay"
           f" LEFT JOIN (SELECT hisse_senedi_kodu k2, yil y2, ay a2, {ci} FROM {N} WHERE {W} GROUP BY 1,2,3) c ON c.k2=f.hisse_senedi_kodu AND c.y2=f.yil AND c.a2=f.ay"
           f" LEFT JOIN (SELECT b.hisse_senedi_kodu k3, b.yil y3, b.ay a3, {bi} FROM {B} b LEFT JOIN (SELECT hisse_senedi_kodu k4, yil y4, ay a4, satir_no s2 FROM {B} WHERE kalem='Toplam Kısa Vadeli Yükümlülükler' AND {W}) t ON t.k4=b.hisse_senedi_kodu AND t.y4=b.yil AND t.a4=b.ay WHERE b.{W.replace(' AND yil',' AND b.yil')} GROUP BY 1,2,3) l ON l.k3=f.hisse_senedi_kodu AND l.y3=f.yil AND l.a3=f.ay"
           f" WHERE f.finansal_tablo_sablonu='default' AND f.{W.replace(' AND yil',' AND f.yil')}")
    outer=", ".join(f"MAX(CASE WHEN a={a} THEN {n} END) {n}{q}" for q,a in [('a',3),('b',9)] for n in names)
    outer2=", ".join(f"MAX(CASE WHEN a={a} THEN {n} END) {n}{q}" for q,a in [('a',6),('b',12)] for n in names)
    return f"SELECT k, y*10+CASE WHEN a>6 THEN 2 ELSE 1 END h, {outer.replace('a=3','a IN (3,9)').replace('a=9','a IN (6,12)')} FROM ({inner}) x GROUP BY 1,2 ORDER BY 1,2 LIMIT 300"
# chunks
ch=[];cur=[];s=0
for c in U:
    n=hc.get(c,22)
    if s+n>300: ch.append(cur);cur=[];s=0
    cur.append(c);s+=n
ch.append(cur)
if __name__=='__main__':
    i=int(sys.argv[1])
    if i<0: print(len(ch),[ (c[0],c[-1],len(c)) for c in ch]);sys.exit()
    s=build(ch[i]); print(len(s),ch[i][0],ch[i][-1],file=sys.stderr); print(s)
