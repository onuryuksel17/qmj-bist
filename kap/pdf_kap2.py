"""Elle indirilen KAP PDF mali tabloları -> kap_items satırları (kaynak='kap_pdf'), şirketten şirkete değişen biçimlere dayanıklı sürüm.
- Metin: pdftotext -layout; taranmış sayfalarda tesseract (tur) OCR (pdf_kap.get_text).
- Bölüm başlıkları büyük/küçük harften bağımsız; her başlık yeni blok açar, 5 satırdan kısa bloklar (içindekiler) atılır.
- Etiket eşleştirme Türkçe büyük harfe çevrilmiş etiket üzerinde.
- Gelir tablosunda 4 değer sütunu varsa başlıktaki dönem başlangıç aylarına göre YTD sütunları seçilir."""
import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import os, re, sys
import numpy as np, pandas as pd
sys.path.insert(0, QMJ_ROOT + 'kap')
from pdf_kap import get_text, MAP

def tu(s): return s.replace('i', 'İ').replace('ı', 'I').upper()
NUM = re.compile(r'^\(?-?[\d\.,]*\d\)?$|^-+$|^—$')

def num(t):
    if set(t) <= set('-—'): return 0.0
    neg = t.startswith('(') or t.startswith('-')
    t = t.strip('()-')
    if re.fullmatch(r'\d{1,3}(\.\d{3})+(,\d+)?', t) or re.fullmatch(r'\d+,\d+', t):
        t = t.replace('.', '').replace(',', '.')
    elif re.fullmatch(r'\d{1,3}(,\d{3})+', t):          # OCR: binlik ayırıcı virgül
        t = t.replace(',', '')
    else:
        t = t.replace('.', '').replace(',', '.')
    try: v = float(t)
    except ValueError: return np.nan
    return -v if neg else v

def section_of(U):
    s = U.strip()
    if len(s) > 130 or s.endswith('.') or len(s.split()) > 16: return 'x'
    if 'DİPNOT' in s and ('FİNANSAL TABLO' in s or 'AÇIKLAMA' in s) and 'TABLOSU' not in s: return 'dip'
    if 'FİNANSAL DURUM TABLO' in s or re.search(r'\bBİLANÇO(SU|LAR)?\b', s): return 'bil'
    if 'NAKİT AKIŞ TABLO' in s or 'NAKİT AKIM TABLO' in s: return 'nak'
    if 'ÖZKAYNAK' in s and 'DEĞİŞİM' in s: return 'ozk'
    if 'KAR VEYA ZARAR' in s and 'TABLO' in s and not s.startswith('DİĞER'): return 'gel'
    if 'GELİR TABLOSU' in s and 'DİĞER KAPSAMLI' not in s: return 'gel'
    if 'DİĞER KAPSAMLI GELİR TABLO' in s: return 'kap'
    return 'x'

def parse_blocks(txt):
    blocks = []; cur = None; mult = 1.0; seen_nak = 0
    for i, line in enumerate(txt.splitlines()):
        if not line.strip(): continue
        U = tu(line)
        if 'BİN TÜRK LİRASI' in U or 'BİN TL' in U or "(000 TL)" in U or '000 TL' in U: mult = 1e3
        sec = section_of(U)
        if sec == 'dip' and seen_nak >= 5: break
        if sec not in ('x', 'dip'):
            cur = dict(sec=sec, rows=[], head=[], mult=mult); blocks.append(cur); continue
        if cur is None: continue
        toks = line.split(); vals = []
        while toks and NUM.match(toks[-1]): vals.insert(0, toks.pop())
        raw = ' '.join(toks).strip()
        if not vals:
            if not cur['rows']: cur['head'].append(U)
            cur['pending'] = raw; continue
        if not raw and cur.get('pending'): raw = cur['pending']
        cur['pending'] = ''
        if not raw or re.match(r'^(DİPNOT|NOT|REFERANS)', tu(raw)):
            if not cur['rows']: cur['head'].append(U)
            continue
        sub = raw.startswith('-') or raw.startswith('–')
        lab = re.sub(r'^[\-–\s]+', '', raw)
        lab = re.sub(r'\s+\d{1,2}(,\d{1,2})*$', '', lab)          # etikete yapışmış dipnot no
        cur['rows'].append((i, tu(lab), sub, vals))
        if cur['sec'] == 'nak': seen_nak += 1
        cur['mult'] = mult
    return [b for b in blocks if len(b['rows']) >= 5]

NOTE = re.compile(r'^\d{1,2}([,\.]\d{1,2})*$')
def pick(vals, sec, interleaved):
    vals = list(vals)
    while len(vals) > 2 and NOTE.match(vals[0]): vals.pop(0)      # baştaki dipnot numaraları
    if len(vals) == 2 and NOTE.match(vals[0]) and not NOTE.match(vals[1]) and sec != 'gel':
        pass
    v = [num(x) for x in vals]
    if len(v) == 1: return v[0], np.nan
    if sec == 'gel' and len(v) >= 4 and interleaved: return v[0], v[2]
    return v[0], v[1]

def extract(blocks):
    o = {}
    rows = {'bil': [], 'gel': [], 'nak': []}
    for b in blocks:
        if b['sec'] not in rows: continue
        inter = False
        if b['sec'] == 'gel':
            h = ' '.join(b['head'])
            st = re.findall(r'1\s+(OCAK|ŞUBAT|MART|NİSAN|MAYIS|HAZİRAN|TEMMUZ|AĞUSTOS|EYLÜL|EKİM|KASIM|ARALIK)', h)
            inter = len(st) >= 4 and st[0] != st[1]
        for (i, U, sub, vals) in b['rows']:
            c, p = pick(vals, b['sec'], inter)
            rows[b['sec']].append((i, U, sub, c * b['mult'] if pd.notna(c) else c))
    B, G, N = rows['bil'], rows['gel'], rows['nak']
    def first(R, rx, after=None, before=None, nosub=False):
        for (i, U, sub, v) in R:
            if after is not None and i <= after: continue
            if before is not None and i >= before: continue
            if nosub and sub: continue
            if re.search(rx, U) and pd.notna(v): return v
        return np.nan
    def pos(R, rx):
        for (i, U, sub, v) in R:
            if re.search(rx, U): return i
        return None
    o['ta'] = first(B, r'^(TOPLAM VARLIKLAR|VARLIKLAR TOPLAMI|TOPLAM AKTİFLER?|AKTİF TOPLAMI)$')
    o['ac'] = first(B, r'^(TOPLAM )?DÖNEN VARLIKLAR( TOPLAMI)?$')
    o['lc'] = first(B, r'^(TOPLAM )?KISA VADELİ YÜKÜMLÜLÜKLER( TOPLAMI)?$')
    o['cash'] = first(B, r'^NAKİT VE NAKİT BENZERLERİ$')
    ikv = pos(B, r'^(TOPLAM )?KISA VADELİ YÜKÜMLÜLÜKLER'); iuv = pos(B, r'^(TOPLAM )?UZUN VADELİ YÜKÜMLÜLÜKLER')
    ioz = pos(B, r'^(TOPLAM )?ÖZKAYNAKLAR|^ÖZSERMAYE|^ANA ORTAKLIĞA AİT')
    ita = pos(B, r'^(TOPLAM VARLIKLAR|VARLIKLAR TOPLAMI|TOPLAM AKTİFLER?)$')
    DEBT = r'BORÇLANMA|FİNANSAL BORÇ|BANKA KREDİ|FİNANSAL KİRALAMA|KİRALAMA İŞLEMLERİNDEN BORÇ|DİĞER FİNANSAL YÜKÜMLÜLÜK'
    def debtsum(lo, hi):
        s = [v for (i, U, sub, v) in B if (lo is None or i > lo) and (hi is None or i < hi) and not sub and re.search(DEBT, U) and pd.notna(v)]
        return float(np.sum(s)) if s else np.nan
    end_tot = ikv is not None and [U for (i, U, s, v) in B if i == ikv][0].startswith('TOPLAM')
    if end_tot:
        ito = ita if ita is not None and ita < ikv else None
        o['stdebt'] = debtsum(ito, ikv); o['ltdebt'] = debtsum(ikv, iuv)
        o['taxp'] = first(B, r'^DÖNEM KARI VERGİ YÜKÜMLÜLÜĞÜ', after=ito, before=ikv)
    else:
        o['stdebt'] = debtsum(ikv, iuv); o['ltdebt'] = debtsum(iuv, ioz)
        o['taxp'] = first(B, r'^DÖNEM KARI VERGİ YÜKÜMLÜLÜĞÜ', after=ikv, before=iuv)
    o['oz'] = first(B, r'^ANA ORTAKLIĞA AİT ÖZKAYNAKLAR')
    o['toz'] = first(B, r'^(TOPLAM )?ÖZKAYNAKLAR( TOPLAMI)?$|^ÖZSERMAYE( TOPLAMI)?$')
    iana = pos(B, r'^ANA ORTAKLIĞA AİT ÖZKAYNAKLAR')
    o['mi'] = first(B, r'^(KONTROL GÜCÜ OLMAYAN PAYLAR|AZINLIK PAYLARI|ANA ORTAKLIK DIŞI PAYLAR)$', after=iana if iana is not None else ioz)
    o['re1'] = first(B, r'^GEÇMİŞ YILLAR(IN)? (KAR|ZARAR)')
    o['re2'] = first(B, r'^NET DÖNEM (KARI|KAR|ZARARI)|^DÖNEM NET (KARI|KAR)')
    o['ps'] = first(B, r'^ÖDENMİŞ SERMAYE$|^SERMAYE$|^ÇIKARILMIŞ SERMAYE$')
    o['ppe'] = first(B, r'^MADDİ DURAN VARLIKLAR$'); o['intg'] = first(B, r'^MADDİ OLMAYAN DURAN VARLIKLAR$')
    o['c_sat'] = first(G, r'^(HASILAT|SATIŞ GELİRLERİ|NET SATIŞLAR|SATIŞLAR)( \(NET\))?$')
    o['c_bk'] = first(G, r'^(BRÜT KAR|TİCARİ FAALİYETLERDEN BRÜT KAR|BRÜT ESAS FAALİYET KAR)')
    o['c_pt'] = first(G, r'^(SÜRDÜRÜLEN FAALİYETLER )?VERGİ ÖNCESİ (KARI|KAR|ZARAR|DÖNEM)')
    o['c_nkt'] = first(G, r'^(DÖNEM KARI|DÖNEM NET KARI|NET DÖNEM KARI|DÖNEM KAR|NET DÖNEM KAR|DÖNEM ZARARI|NET DÖNEM ZARARI)')
    idag = pos(G, r'DAĞILIMI')
    o['c_nk'] = first(G, r'^ANA ORTAKLIK PAYLARI$', after=idag) if idag is not None else first(G, r'^ANA ORTAKLIK PAYLARI$')
    o['c_fi'] = first(G, r'^(FİNANSMAN GELİRLERİ|FİNANSAL GELİRLER|FİNANSMAN GELİRİ)$')
    o['c_fe'] = first(G, r'^(FİNANSMAN GİDERLERİ|FİNANSAL GİDERLER|FİNANSMAN GİDERİ)( \(-\))?$')
    o['c_dp'] = first(N, r'AMORTİSMAN')
    o['c_wc'] = first(N, r'^İŞLETME SERMAYESİNDE(Kİ)? GERÇEKLEŞEN DEĞİŞİM|^İŞLETME SERMAYESİNDEKİ (NET )?DEĞİŞİM')
    cap = first(N, r'^MADDİ VE MADDİ OLMAYAN DURAN VARLIK.*ALIM')
    if pd.isna(cap) or cap == 0:
        s = [v for (i, U, sub, v) in N if re.search(r'MADDİ.*(ALIM|SATIN AL)|SATIN ALINAN MADDİ', U) and 'SATIŞ' not in U and pd.notna(v)]
        cap = float(np.sum(s)) if s else np.nan
    o['c_capex'] = -abs(cap) if pd.notna(cap) else np.nan
    dv = [abs(v) for (i, U, sub, v) in N if re.search(r'TEMETTÜ|KAR PAYI|KÂR PAYI', U) and re.search(r'ÖDENEN|ÖDEME|DAĞITILAN', U)
          and not re.search(r'KONTROL GÜCÜ OLMAYAN|AZINLIK|ALINAN|TAHSİL|GELİR', U) and pd.notna(v)]
    o['c_div'] = float(np.sum(dv)) if dv else (0.0 if N else np.nan)
    return o

def clean(o):
    ta = o['ta']
    if pd.notna(ta) and ta > 0:
        for c in ['c_dp', 'c_wc', 'c_capex', 'c_div', 'c_fi', 'c_fe']:
            if pd.notna(o[c]) and abs(o[c]) > 1.5 * ta: o[c] = np.nan
        for c in ['c_sat', 'c_bk', 'c_pt', 'c_nk', 'c_nkt']:
            if pd.notna(o[c]) and abs(o[c]) > 6 * ta: o[c] = np.nan
        for c in ['c_sat', 'c_bk', 'c_pt', 'c_nk', 'c_nkt', 'c_dp', 'c_capex']:
            if pd.notna(o[c]) and o[c] != 0 and abs(o[c]) < 1e-5 * ta: o[c] = np.nan   # OCR artığı
        if pd.notna(o['c_capex']) and abs(o['c_capex']) > 0.5 * ta: o['c_capex'] = np.nan
        for c in ['lc', 'ac']:
            if pd.notna(o[c]) and o[c] < 0.005 * ta: o[c] = np.nan
        for c in ['stdebt', 'ltdebt', 'cash', 'ppe', 'intg', 'mi', 'taxp']:
            if pd.notna(o[c]) and abs(o[c]) > 1.01 * ta: o[c] = np.nan
    return o

def valid(o):
    ta = o['ta']
    if not (pd.notna(ta) and ta > 0): return False
    for c in ['ac', 'lc']:
        if pd.notna(o[c]) and not (0 <= o[c] <= ta * 1.01): return False
    eq = o['oz'] if pd.notna(o['oz']) else o['toz']
    if pd.notna(eq) and abs(eq) > ta * 1.01: return False
    return True

if __name__ == '__main__':
    S = _os.environ.get('KAP_RAW', QMJ_ROOT + 'raw/kap/')
    out = []
    for f, (k, y, q) in sorted(MAP.items(), key=lambda x: x[1]):
        if not os.path.exists(S + f): continue
        cache = QMJ_ROOT + 'kap/pdf/' + re.sub(r'\W', '_', f) + '.txt'
        if os.path.exists(cache): txt = open(cache).read()
        else:
            txt = get_text(S + f, 22); open(cache, 'w').write(txt)
        o = clean(extract(parse_blocks(txt)))
        ok = valid(o)
        if not ok:                                                 # bilanço güvenilmezse yalnız akım kalemleri değil, satır tamamen dışarı
            o = {kk: np.nan for kk in o}
        out.append(dict(kod=k, y=y, qq=q, kaynak='kap_pdf', yayin='', tur='pdf', dosya=f, gecerli=ok, **o))
    R = pd.DataFrame(out); R.to_parquet(QMJ_ROOT + 'kap/pdf_items.parquet', index=False)
    pd.set_option('display.width', 260)
    print(R[['kod', 'y', 'qq', 'gecerli', 'ta', 'ac', 'lc', 'oz', 'toz', 'mi', 'ps', 'c_sat', 'c_bk', 'c_nk', 'c_nkt', 'c_dp', 'c_wc', 'c_capex', 'c_div', 'stdebt', 'ltdebt']].to_string())
