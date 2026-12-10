import json,sys,glob,csv,io
J='/root/.claude/projects/-home-claude/2abf2ef7-44d5-55f3-91c1-2ecdbd35a73d.jsonl'
def load():
    uses={};res={}
    for line in open(J):
        try:d=json.loads(line)
        except:continue
        m=d.get('message',{})
        c=m.get('content') if isinstance(m,dict) else None
        if not isinstance(c,list):continue
        for b in c:
            if b.get('type')=='tool_use': uses[b['id']]=b.get('input',{})
            elif b.get('type')=='tool_result':
                t=b.get('content')
                if isinstance(t,list): t=''.join(x.get('text','') for x in t if isinstance(x,dict))
                res[b['tool_use_id']]=t
    return uses,res
def table(txt):
    try:o=json.loads(txt)
    except Exception:
        i=txt.find('{"row_count"');o=json.loads(txt[i:txt.rfind('}')+1])
    lines=[l for l in o['table'].split('\n') if l.strip()]
    hdr=[x.strip() for x in lines[0].strip('|').split('|')]
    rows=[[x.strip() for x in l.strip('|').split('|')] for l in lines[2:]]
    return hdr,rows,o['row_count']
if __name__=='__main__':
    pat,out=sys.argv[1],sys.argv[2]
    uses,res=load();H=None;R=[]
    for k,inp in uses.items():
        if pat in str(inp.get('purpose','')) and k in res:
            try: h,r,n=table(res[k])
            except Exception: continue
            H=h;R+=r;print(inp["purpose"],n,len(r))
    seen=set();w=csv.writer(open(out,'w'));w.writerow(H)
    for r in R:
        t=tuple(r)
        if t not in seen: seen.add(t);w.writerow(r)
    print('rows',len(seen))
