import os as _os; QMJ_ROOT = _os.environ.get('QMJ_ROOT', _os.path.abspath(_os.path.join(_os.path.dirname(__file__), '..', '..'))).replace('\\', '/').rstrip('/') + '/'  # repo root (override with env var QMJ_ROOT)
import sys,glob,pandas as pd,os
sys.path.insert(0,os.path.dirname(__file__)); from parsefile import parse
D=[]
for f in sorted(glob.glob('/root/.claude/projects/-home-claude/2abf2ef7-44d5-55f3-91c1-2ecdbd35a73d/tool-results/mcp-Fintables-veri_sorgula-*.txt')):
    try: h,r,n=parse(f)
    except: continue
    if h[:3]==['k','b','n31'] and len(h)==50: D.append(pd.DataFrame(r,columns=h))
P=pd.concat(D).drop_duplicates(['k','b']).sort_values(['k','b']); P.to_csv(QMJ_ROOT + 'bt_long/corr3d.csv',index=False)
print(len(D),'files',len(P),'rows',P.k.nunique(),'firms')
