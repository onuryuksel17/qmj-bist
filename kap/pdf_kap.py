"""KAP'tan elle indirilen 'Mali Tablo ve Dipnotları' PDF'leri -> kap_items satırları (kaynak='kap_pdf').
pdftotext -layout ile ilk sayfalardaki finansal durum, kar veya zarar ve nakit akış tabloları okunur.
Değer sütunları: satır sonundaki sayısal öbekler; gelir tablosunda 4 sütun varsa ilk ikisi (YTD cari, YTD önceki).
Etiketler KAP şablon adlarına (büyük/küçük harf) eşlenir, sonra map_kap.extract ile aynı kalemler çıkarılır."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import glob, os, re, subprocess, sys
import numpy as np, pandas as pd
sys.path.insert(0, QMJ_ROOT + 'kap')
from map_kap import extract, norm

def tr_upper(s): return s.replace('i', 'İ').replace('ı', 'I').upper()

CANON = ['TOPLAM VARLIKLAR', 'TOPLAM DÖNEN VARLIKLAR', 'TOPLAM KISA VADELİ YÜKÜMLÜLÜKLER', 'TOPLAM UZUN VADELİ YÜKÜMLÜLÜKLER',
         'Nakit ve Nakit Benzerleri', 'Kısa Vadeli Borçlanmalar', 'Uzun Vadeli Borçlanmalar', 'Uzun Vadeli Borçlanmaların Kısa Vadeli Kısımları',
         'Diğer Finansal Yükümlülükler', 'Dönem Karı Vergi Yükümlülüğü', 'Ana Ortaklığa Ait Özkaynaklar', 'TOPLAM ÖZKAYNAKLAR',
         'Kontrol Gücü Olmayan Paylar', 'Geçmiş Yıllar Karları veya Zararları', 'Net Dönem Karı veya Zararı', 'Ödenmiş Sermaye',
         'Maddi Duran Varlıklar', 'Maddi Olmayan Duran Varlıklar', 'Hasılat', 'BRÜT KAR (ZARAR)', 'TİCARİ FAALİYETLERDEN BRÜT KAR (ZARAR)',
         'SÜRDÜRÜLEN FAALİYETLER VERGİ ÖNCESİ KARI (ZARARI)', 'DÖNEM KARI (ZARARI)', 'Dönem Karının (Zararının) Dağılımı',
         'Ana Ortaklık Payları', 'Finansman Gelirleri', 'Finansman Giderleri', 'İşletme Sermayesinde Gerçekleşen Değişimler']
CMAP = {tr_upper(c): c for c in CANON}
NUM = re.compile(r'^\(?-?[\d\.]+(,\d+)?\)?$|^-$')

def num(t):
    if t == '-': return 0.0
    neg = t.startswith('(')
    t = t.strip('()').replace('.', '').replace(',', '.')
    try: v = float(t)
    except ValueError: return np.nan
    return -v if neg else v

def get_text(path, last=20):
    pages = []
    for pg in range(1, last + 1):
        t = subprocess.run(['pdftotext', '-layout', '-f', str(pg), '-l', str(pg), path, '-'], capture_output=True, text=True).stdout
        if not t and pg > 1:
            info = subprocess.run(['pdfinfo', path], capture_output=True, text=True).stdout
            n = int(re.search(r'Pages:\s+(\d+)', info).group(1)) if 'Pages' in info else 0
            if pg > n: break
        if len(t.strip()) < 300:                                 # taranmış sayfa -> OCR
            img = f'/tmp/ocr_{os.getpid()}'
            subprocess.run(['pdftoppm', '-r', '300', '-f', str(pg), '-l', str(pg), '-gray', '-png', path, img], capture_output=True)
            ims = sorted(glob.glob(img + '*.png'))
            if ims:
                t = subprocess.run(['tesseract', ims[0], 'stdout', '-l', 'tur', '--psm', '6'], capture_output=True, text=True).stdout
                for f in ims: os.remove(f)
        pages.append(t)
    return '\n'.join(pages)

def parse_pdf(path, kod, y, qq):
    txt = get_text(path)
    sec = None; mult = 1.0; rows = []; pending = ''
    for i, line in enumerate(txt.splitlines()):
        U = tr_upper(line)
        hdr = line.strip() == tr_upper(line.strip()) and len(line.strip()) < 90      # başlıklar büyük harfli, metin değil
        if 'DİPNOTLAR' in U and 'FİNANSAL TABLOLARA' in U and sum(r[0] == 'nak' for r in rows) >= 5: break
        if 'İŞLETME FAALİYETLERİNDEN NAKİT AKIŞ' in U and sec != 'nak' and not any(r[0] == 'nak' for r in rows): sec = 'nak'
        if not hdr and sec is None: continue
        if hdr and 'FİNANSAL DURUM TABLO' in U: sec = 'bil'; continue
        if hdr and 'KAR VEYA ZARAR' in U and 'TABLO' in U and 'DİĞER KAPSAMLI' not in U: sec = 'gel'; continue
        if hdr and 'DİĞER KAPSAMLI GELİR TABLO' in U or 'ÖZKAYNAKLAR DEĞİŞİM' in U or 'ÖZKAYNAK DEĞİŞİM' in U: sec = None; continue
        if hdr and 'NAKİT AKIŞ TABLO' in U: sec = 'nak'; continue
        if 'BİN TÜRK LİRASI' in U or "BİN TL" in U: mult = 1e3
        if 'MİLYON TÜRK LİRASI' in U: mult = 1e6
        if sec is None or not line.strip(): continue
        toks = line.split()
        vals = []
        while toks and NUM.match(toks[-1]): vals.insert(0, toks.pop())
        label = ' '.join(toks).strip()
        if not vals:
            pending = label; continue
        if not label and pending: label = pending        # değeri alt satıra kaymış çok satırlı etiket
        pending = ''
        if not label or re.match(r'^(Dipnot|Referansları|\d{4})', label): continue
        if sec == 'gel' and len(vals) >= 4: cur, prev = vals[-4], vals[-3]
        elif len(vals) >= 2: cur, prev = vals[-2], vals[-1]
        else: cur, prev = vals[-1], None
        lab = norm(label)
        lab = CMAP.get(tr_upper(lab), lab)
        rows.append((sec, i, lab, num(cur) * mult, (num(prev) * mult) if prev else np.nan))
    d = pd.DataFrame(rows, columns=['bolum', 'sira', 'kalem', 'cari', 'onceki'])
    d['k'] = d.kalem
    return d

def run(files):
    out = []
    for path, kod, y, qq in files:
        d = parse_pdf(path, kod, y, qq)
        bil, gel, nak = d[d.bolum == 'bil'], d[d.bolum == 'gel'], d[d.bolum == 'nak']
        o = extract(bil, gel, nak, 'cari')
        out.append(dict(kod=kod, y=y, qq=qq, kaynak='kap_pdf', yayin='', tur='pdf', dosya=os.path.basename(path), **o))
    return pd.DataFrame(out)

MAP = {
 'Trakya Cam Sanayii A.Ş. 31.12.2018 Mali Tablo ve Dipnotları.pdf': ('TRKCM', 2018, 4), 'Trakya Cam Sanayii A.Ş. 31.03.2019 Mali Tablo ve Dipnotları.pdf': ('TRKCM', 2019, 1),
 'TRKCM_30.06.2019 Mali Tablo ve Dipnotları.pdf': ('TRKCM', 2019, 2), 'TRKCM_30.09.2019 Mali Tablo ve Dipnotları.pdf': ('TRKCM', 2019, 3),
 'TRKCM_31.12.2019 Mali Tablo ve Dipnotları.pdf': ('TRKCM', 2019, 4), 'TRKCM_31.03.2020 Mali Tablo ve Dipnotları.pdf': ('TRKCM', 2020, 1),
 'TRKCM_30.06.2020 Mali Tablo ve Dipnotları.pdf': ('TRKCM', 2020, 2),
 'ANACM (3).pdf': ('ANACM', 2018, 4), 'ANACM (2).pdf': ('ANACM', 2019, 4), 'ANACM (1).pdf': ('ANACM', 2020, 1), 'ANACM.pdf': ('ANACM', 2020, 2),
 'Denizli Cam Spk Raporu 31.12.2018.pdf': ('DENCM', 2018, 4), 'Denizli Cam Spk Raporu 31.12.2019.pdf': ('DENCM', 2019, 4),
 'DENİZLİ CAM - 31.03.2020 - SPK raporu.pdf': ('DENCM', 2020, 1), 'DENİZLİ CAM - 30.06.2020 - SPK raporu.pdf': ('DENCM', 2020, 2),
 'Soda Aralık 2018.pdf': ('SODA', 2018, 4), 'Soda Aralık 2019.pdf': ('SODA', 2019, 4), 'Soda Sanayii A.Ş. Mart 2020 Rapor.pdf': ('SODA', 2020, 1),
 'SODA SANAYİİ A.Ş. 30.06.2020 RAPOR.pdf': ('SODA', 2020, 2),
 'Kipa 28022017.pdf': ('KIPA', 2016, 4), 'Kipa 28052017.pdf': ('KIPA', 2017, 1), 'KİPA Rapor 1 Mart - 31 Ağustos 2017.pdf': ('KIPA', 2017, 2),
 'Kipa Rapor 1 Mart - 30 Kasım 2017.pdf': ('KIPA', 2017, 3),
 'Doğan Gazetecilik 31.12.2016 (2).pdf': ('DGZTE', 2016, 4), 'Doğan Gazetecilik 31.03.2017.pdf': ('DGZTE', 2017, 1), 'Doğan Gazetecilik 30 06 2017.pdf': ('DGZTE', 2017, 2),
 'Doğan Gazetecilik 30.09.2017.pdf': ('DGZTE', 2017, 3), 'Doğan Gazetecilik 31 12 2017.pdf': ('DGZTE', 2017, 4), 'DGZTE 31 03 2018 finansal Rapor.pdf': ('DGZTE', 2018, 1),
 'Demirören Gazetecilik 30 06 2018.pdf': ('DGZTE', 2018, 2), 'Demirören Gazetecilik 30 09 2018.pdf': ('DGZTE', 2018, 3),
 'IZOCAM - 31 12 2016 - SPK - TR (FİNAL) 15.02.2017.pdf': ('IZOCM', 2016, 4), 'İzocam 31.12.2017 SPK Rapor.pdf': ('IZOCM', 2017, 4),
 'İzocam Ticaret SPK Rapor 30.06.2018.pdf': ('IZOCM', 2018, 2), 'Izocam Tic.ve San. A.S.30.09.2018 Finansal Rapor.pdf': ('IZOCM', 2018, 3),
 'İzocam 31 Aralık 2018 TR Rapor.pdf': ('IZOCM', 2018, 4), '31 Mart 2019 Finasal Tablo ve Dipnotları.pdf': ('IZOCM', 2019, 1),
 'İzocam Ticaret SPK Rapor 30.06.2019.pdf': ('IZOCM', 2019, 2),
 'NTTUR 31122013 MALİ TABLO DİPNOTLARI.pdf': ('NTTUR', 2013, 4), 'NT SPK Rapor 06.16.pdf': ('NTTUR', 2016, 2), 'NT SPK Rapor 09.16.pdf': ('NTTUR', 2016, 3),
 'NT SPK Rapor 12.16.pdf': ('NTTUR', 2016, 4), 'NT SPK Rapor 03.17.pdf': ('NTTUR', 2017, 1), 'NT SPK Rapor 06.2017.pdf': ('NTTUR', 2017, 2),
 'BİMEKS SPK 31.12.2016.pdf': ('BMEKS', 2016, 4), 'BİMEKS SPK 31.03.2017.pdf': ('BMEKS', 2017, 1), 'Bimeks 2017-6 Denetim Raporu.pdf': ('BMEKS', 2017, 2),
 'Bimeks 2017-9 Denetim Raporu.pdf': ('BMEKS', 2017, 3), 'Bimeks 2017 yılı Denetçi Raporu.pdf': ('BMEKS', 2017, 4), 'Bimeks 2018-3 Rapor.pdf': ('BMEKS', 2018, 1),
 'Bimeks 2018-6 Rapor (1).pdf': ('BMEKS', 2018, 2), 'Bimeks 2018-9 Rapor.pdf': ('BMEKS', 2018, 3),
 'finansaltablolar 31122018.pdf': ('ASLAN', 2018, 4), 'Finansal Tablolar 30062019.pdf': ('ASLAN', 2019, 2), 'Aslan Çimento 31.12 .2019 Finansal Tablolar.pdf': ('ASLAN', 2019, 4),
 'BOLUC 31.12.2018 FİNANSAL TABLO VE DİPNOTLAR.pdf': ('BOLUC', 2018, 4), 'BOLUC 30.06.2019 FİNANSAL TABLO VE DİPNOTLAR.pdf': ('BOLUC', 2019, 2),
 'BOLUC 31.12.2019 FİNANSAL TABLO VE DİPNOTLAR.pdf': ('BOLUC', 2019, 4),
 'Ünye Çimento Finansal Tablolar 31.12.2018.pdf': ('UNYEC', 2018, 4), 'Ünye Çimento 30 06 2019 Dipnotlar.pdf': ('UNYEC', 2019, 2),
 'Ünye Çimento Finansal Raporlar 31.12.2019.pdf': ('UNYEC', 2019, 4),
 'ANEL T 31_12_2016.pdf': ('ANELT', 2016, 4), 'AnelTelekom_31.12.2017Dipnot.pdf': ('ANELT', 2017, 4), 'ANELT_30062018_Dipnot.pdf': ('ANELT', 2018, 2),
 'Olmuksan Rapor 31.12.2021.pdf': ('OLMK', 2021, 4), 'Olmuksan Rapor 31.03.2022.pdf': ('OLMK', 2022, 1), 'Olmuksan 30.06.2022 Consolidated-KAP.pdf': ('OLMK', 2022, 2),
 'Özbal Denetim Raporu 31.12.2020.pdf': ('OZBAL', 2020, 4), 'Özbal 30062021 Denetim Raporu.pdf': ('OZBAL', 2021, 2), 'ÖZBAL 30.09.2021 Finansal Rapor.pdf': ('OZBAL', 2021, 3),
}

if __name__ == '__main__':
    S = _os.environ.get('KAP_RAW', QMJ_ROOT + 'raw/kap/')
    files = [(S + f, k, y, q) for f, (k, y, q) in MAP.items() if os.path.exists(S + f)]
    print('dosya', len(files))
    R = run(sorted(files, key=lambda x: (x[1], x[2], x[3])))
    R.to_parquet(QMJ_ROOT + 'kap/pdf_items.parquet', index=False)
    pd.set_option('display.width', 250)
    print(R[['kod', 'y', 'qq', 'ta', 'ac', 'lc', 'oz', 'mi', 'ps', 'c_sat', 'c_bk', 'c_nk', 'c_dp', 'c_wc', 'c_capex', 'c_div']].to_string())
