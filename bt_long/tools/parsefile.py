import json,sys,csv,glob,os
sys.path.insert(0,os.path.dirname(__file__)); from ext import table
def parse(path):
    t=open(path).read()
    try:
        o=json.loads(t)
        if isinstance(o,list): t=''.join(x.get('text','') for x in o if isinstance(x,dict))
        elif isinstance(o,dict) and 'table' not in o and 'text' in o: t=o['text']
    except Exception: pass
    return table(t)
if __name__=='__main__':
    h,r,n=parse(sys.argv[1]); print(h[:5],len(h),n,len(r)); print(r[0][:8]); print(r[-1][:3])
