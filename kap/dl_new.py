import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import sys, glob, os, zipfile, pandas as pd
sys.path.insert(0,QMJ_ROOT + 'kap')
import parse_new
S=_os.environ.get('KAP_RAW', QMJ_ROOT + 'raw/kap/')
K=set(open('dl_codes.txt').read().split(','))
B=[]
for f in sorted(glob.glob(S+'*.zip')):
    try: z=zipfile.ZipFile(f)
    except zipfile.BadZipFile: continue
    for m in z.namelist():
        mm=parse_new.FN.match(os.path.basename(m))
        if mm and set(mm.group(1).split('-'))&K: B.append(parse_new.parse(z.read(m), os.path.basename(m)))
D=pd.concat(B); D.to_parquet('new_long_dl.parquet'); print(len(B), D.kodlar.nunique(), sorted(D.kodlar.unique()))
