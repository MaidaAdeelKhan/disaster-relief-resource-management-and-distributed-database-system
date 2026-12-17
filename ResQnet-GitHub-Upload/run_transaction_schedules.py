import csv, json, itertools, zipfile
from pathlib import Path
# Four transactions, each with three data operations.
T={1:[('R','A'),('W','A'),('W','B')],2:[('R','B'),('W','B'),('W','C')],3:[('R','C'),('W','C'),('W','D')],4:[('R','D'),('W','D'),('W','A')]}
def build(order):
    pos={i:0 for i in T}; out=[]
    for i in order:
        op,x=T[i][pos[i]]; pos[i]+=1; out.append((i,op,x))
    return out
def signature(s):
    last={x:0 for x in 'ABCD'}; reads={}
    for i,op,x in s:
        if op=='R': reads[i,x]=last[x]
        else: last[x]=i
    return reads,last
serial={p:build([i for i in p for _ in range(3)]) for p in itertools.permutations(T)}
schedules={'Serial':serial[(1,2,3,4)],'Interleaved':build([1,1,1,2,2,3,2,3,3,4,4,4]),'Cyclic':build([1,2,3,4]*3)}
# A separate blind-write example demonstrates view but not conflict serializability.
schedules['Blind writes']=[(1,'W','X'),(2,'W','X'),(1,'W','X')]
rows=[]; details={}
for name,s in schedules.items():
    ids=sorted({i for i,_,_ in s}); edges=sorted({(i,j) for k,(i,a,x) in enumerate(s) for j,b,y in s[k+1:] if i!=j and x==y and 'W' in (a,b)})
    orders=list(itertools.permutations(ids)); conflict=[p for p in orders if all(p.index(i)<p.index(j) for i,j in edges)]
    def sig(seq):
        last={}; reads={}; count={}
        for i,op,x in seq:
            if op=='R':
                k=(i,x); count[k]=count.get(k,0)+1; reads[i,x,count[k]]=last.get(x,0)
            else: last[x]=i
        return reads,last
    view=[p for p in orders if sig(s)==sig([e for i in p for e in s if e[0]==i])]
    rows.append([name,str(bool(conflict)),str(bool(view)),str(edges),str(conflict),str(view)])
    details[name]={'operations':s,'edges':edges,'conflict_serial_orders':conflict,'view_serial_orders':view}
# Explicit commit/read-from examples, independent of the schedules above.
recovery=[['Recoverable but not cascadeless','W1(A), R2(A), C1, C2',True,False,False],['Nonrecoverable','W1(A), R2(A), C2, A1',False,False,False],['Strict','W1(A), C1, R2(A), W2(A), C2',True,True,True]]
p=Path('evidence/transaction_schedules'); p.mkdir(parents=True,exist_ok=True)
with (p/'serializability.csv').open('w',newline='') as f:
    w=csv.writer(f); w.writerow(['Schedule','Conflict serializable','View serializable','Edges','Conflict orders','View orders']); w.writerows(rows)
with (p/'recoverability.csv').open('w',newline='') as f:
    w=csv.writer(f); w.writerow(['Example','Schedule','Recoverable','Cascadeless','Strict']); w.writerows(recovery)
(p/'schedules.json').write_text(json.dumps(details,indent=2))
# DOT precedence graphs, no Graphviz installation required to generate source.
for name,d in details.items():
    nodes=sorted({i for i,_,_ in d['operations']}); lines=['digraph G {']+[f' T{i};' for i in nodes]+[f' T{i} -> T{j};' for i,j in d['edges']]+['}']; (p/(name.replace(' ','_')+'.dot')).write_text('\n'.join(lines))
with zipfile.ZipFile('transaction_schedules_results.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in p.iterdir(): z.write(f,f.name)
    z.write(__file__,Path(__file__).name)
for r in rows: print(r[:3])
print('Created transaction_schedules_results.zip')
