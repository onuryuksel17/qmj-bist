import sys
G='hisse_finansal_tablolari_gelir_tablosu_kalemleri'; N='hisse_finansal_tablolari_nakit_akis_tablosu_kalemleri'
DP='Amortisman ve İtfa Gideri İle İlgili Düzeltmeler'; WC='İşletme Sermayesinde Gerçekleşen Değişimler'; CX='Maddi ve Maddi Olmayan Duran Varlıkların Alımından Kaynaklanan Nakit Çıkışları'
inc=[('sat',"'Satış Gelirleri'",'try_donemsel',4),('bk',"'Brüt Kar (Zarar)'",'try_donemsel',4),('nk',"'Ana Ortaklık Payları'",'try_donemsel',4),
 ('eb',"'Finansman Geliri (Gideri) Öncesi Faaliyet Karı (Zararı)'",'try_donemsel',4),('pt',"'Sürdürülen Faaliyetler Vergi Öncesi Karı (Zararı)'",'try_donemsel',4),
 ('su',"'Satış Gelirleri'",'usd_donemsel',3),('bu',"'Brüt Kar (Zarar)'",'usd_donemsel',3),('nu',"'Ana Ortaklık Payları'",'usd_donemsel',3)]
cf=[('ak',f"'{DP}','{WC}'",'try_donemsel',4),('cx',f"'{CX}'",'try_donemsel',4),('cu',f"'{DP}','{WC}','{CX}'",'usd_donemsel',3)]
lo,hi=sys.argv[1],sys.argv[2]
W=f"hisse_senedi_kodu>='{lo}' AND hisse_senedi_kodu<'{hi}' AND yil IN (2022,2023) AND ay IN (3,6,9)"
gi=", ".join(f"ROUND(SUM(CASE WHEN kalem IN ({c}) THEN {col} END)/1e{u}) {n}" for n,c,col,u in inc)
ci=", ".join(f"ROUND(SUM(CASE WHEN kalem IN ({c}) THEN {col} END)/1e{u}) {n}" for n,c,col,u in cf)
names=[n for n,*_ in inc]+[n for n,*_ in cf]
inner=(f"SELECT g.k, g.y, g.a, {', '.join(names)} FROM (SELECT hisse_senedi_kodu k, yil y, ay a, {gi} FROM {G} WHERE {W} GROUP BY 1,2,3) g "
       f"LEFT JOIN (SELECT hisse_senedi_kodu k2, yil y2, ay a2, {ci} FROM {N} WHERE {W} GROUP BY 1,2,3) c ON c.k2=g.k AND c.y2=g.y AND c.a2=g.a")
outer=", ".join(f"MAX(CASE WHEN a={a} THEN {n} END) {n}{i}" for i,a in [(1,3),(2,6),(3,9)] for n in names)
print(f"SELECT k, y, {outer} FROM ({inner}) x GROUP BY 1,2 ORDER BY 1,2 LIMIT 300")
