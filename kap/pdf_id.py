import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import glob, os, re, subprocess, hashlib, pandas as pd
S=_os.environ.get('KAP_RAW', QMJ_ROOT + 'raw/kap/')
FIRMS=[('TRKCM','TRAKYA CAM'),('ANACM','ANADOLU CAM'),('DENCM','DENİZLİ CAM'),('SODA','SODA SANAY'),('KIPA','KİPA'),('BOYP','BEYMEN'),
       ('DGZTE','GAZETECİLİK'),('IZOCM','İZOCAM'),('NTTUR','NET TURİZM'),('BMEKS','BİMEKS'),('ASLAN','ASLAN ÇİMENTO'),('BOLUC','BOLU ÇİMENTO'),
       ('UNYEC','ÜNYE ÇİMENTO'),('ANELT','ANEL TELEKOM'),('OLMK','OLMUKSAN'),('OZBAL','ÖZBAL')]
AY={'OCAK':1,'ŞUBAT':2,'MART':3,'NİSAN':4,'MAYIS':5,'HAZİRAN':6,'TEMMUZ':7,'AĞUSTOS':8,'EYLÜL':9,'EKİM':10,'KASIM':11,'ARALIK':12}
def tu(s): return s.replace('i','İ').replace('ı','I').upper()
rows=[]; seen={}
for p in sorted(glob.glob(S+'*.pdf')):
    h=hashlib.md5(open(p,'rb').read()).hexdigest()
    t=subprocess.run(['pdftotext','-layout','-f','1','-l','8',p,'-'],capture_output=True,text=True).stdout
    U=tu(t)
    firm=None
    for k,kw in FIRMS:
        if kw in U[:20000]: firm=k; break
    # bilanço tarihi: 'FİNANSAL DURUM' başlığından sonraki ilk tarih
    i=U.find('FİNANSAL DURUM TABLO'); j=U.find('BİLANÇO')
    pos=i if i>=0 else j
    seg=U[pos:pos+1500] if pos>=0 else U[:3000]
    m=re.search(r'(\d{1,2})\s+(OCAK|ŞUBAT|MART|NİSAN|MAYIS|HAZİRAN|TEMMUZ|AĞUSTOS|EYLÜL|EKİM|KASIM|ARALIK)\s+(\d{4})',seg)
    m2=re.search(r'(\d{2})[\./](\d{2})[\./](\d{4})',seg)
    d=None
    if m: d=(int(m.group(3)),AY[m.group(2)],int(m.group(1)))
    elif m2: d=(int(m2.group(3)),int(m2.group(2)),int(m2.group(1)))
    dup=seen.get(h); seen.setdefault(h,os.path.basename(p))
    rows.append(dict(dosya=os.path.basename(p),firma=firm,tarih=d,metin=len(t),kopya=dup))
R=pd.DataFrame(rows); pd.set_option('display.width',250); pd.set_option('display.max_colwidth',70)
print(R.to_string()); R.to_pickle(QMJ_ROOT + 'kap/pdf/id.pkl')
