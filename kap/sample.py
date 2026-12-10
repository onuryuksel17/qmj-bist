import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import sys, glob, os, zipfile, pandas as pd
sys.path.insert(0,QMJ_ROOT + 'kap')
import parse_mt, parse_new
S=_os.environ.get('KAP_RAW', QMJ_ROOT + 'raw/kap/')
K=set(sys.argv[1].split(','))
A,B=[],[]
for f in sorted(glob.glob(S+'*.zip')):
    try: z=zipfile.ZipFile(f)
    except zipfile.BadZipFile: continue
    for m in z.namelist():
        b=os.path.basename(m)
        if b.startswith('MT_') and b[3:-4] in K: A.append(parse_mt.parse_bytes(z.read(m), os.path.basename(f)+'::'+b))
        mm=parse_new.FN.match(b)
        if mm and set(mm.group(1).split('-'))&K: B.append(parse_new.parse(z.read(m), b))
for p in glob.glob(QMJ_ROOT + 'kap/rar21/MT_*.xls'):
    if os.path.basename(p)[3:-4] in K: A.append(parse_mt.parse_bytes(open(p,'rb').read(),'rar21::'+os.path.basename(p)))
pd.concat(A).to_parquet('s_mt.parquet'); pd.concat(B).to_parquet('s_new.parquet'); print(len(A),len(B))
