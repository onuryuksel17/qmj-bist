import glob,sys,os,pandas as pd
sys.path.insert(0,os.path.dirname(__file__)); from parsefile import parse
fs=sorted(glob.glob('/root/.claude/projects/-home-claude/2abf2ef7-44d5-55f3-91c1-2ecdbd35a73d/tool-results/mcp-Fintables-veri_sorgula-*.txt'))
D=[]
for f in fs:
    try: h,r,n=parse(f)
    except Exception as e: continue
    if h[:3]==['k','h','pba']: D.append(pd.DataFrame(r,columns=h)); 
P=pd.concat(D).drop_duplicates(['k','h'])
P.to_csv('panel_raw.csv',index=False)
print(len(D),'files',len(P),'rows',P.k.nunique(),'firms')
U=pd.read_csv('univ.csv').k
print('missing firms:',sorted(set(U)-set(P.k))[:200].__len__())
