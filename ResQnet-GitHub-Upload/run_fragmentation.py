import csv, json, zipfile, hashlib
from pathlib import Path
from datetime import date, datetime
from decimal import Decimal
from pymongo import MongoClient, WriteConcern
from bson.decimal128 import Decimal128
from config.db_connection import get_connection

p=Path('evidence/fragmentation'); p.mkdir(parents=True,exist_ok=True)
c=MongoClient('mongodb://localhost:27018,localhost:27019,localhost:27020/?replicaSet=ResQNetRS',serverSelectionTimeoutMS=15000)
db=c.get_database('ResQNetFragments',write_concern=WriteConcern(w=3,wtimeout=30000))
sql=get_connection(); cur=sql.cursor()
def convert(v):
    if isinstance(v,Decimal): return Decimal128(v)
    if isinstance(v,datetime): return v.isoformat(timespec='microseconds')
    if isinstance(v,date): return v.isoformat()
    if isinstance(v,(str,int,float,bool)) or v is None: return v
    return str(v)
def rows(q):
    cur.execute(q); cols=[x[0] for x in cur.description]
    while True:
        batch=cur.fetchmany(2000)
        if not batch: break
        for r in batch: yield dict(zip(cols,map(convert,r)))
def digest(d):
    return hashlib.sha256(json.dumps(d,sort_keys=True,default=str).encode()).hexdigest()
centers={r['CenterID']:r['CenterName'] for r in rows('SELECT CenterID,CenterName FROM ReliefCenters')}
print('Centers:',centers)
results=[]
def horizontal(table,key,q,derived=False):
    names={i:f'{table}_{i}' for i in centers}
    for n in names.values(): db[n].delete_many({})
    expected={i:{} for i in centers}; buffers={i:[] for i in centers}
    for d in rows(q):
        site=d.pop('FragmentCenter') if derived else d['CenterID']; k=d[key]; d['_id']=k
        expected[site][k]=digest(d); buffers[site].append(d)
        if len(buffers[site])>=2000: db[names[site]].insert_many(buffers[site]); buffers[site]=[]
    for i,b in buffers.items():
        if b: db[names[i]].insert_many(b)
    seen=set(); disjoint=True; exact=True
    for i,n in names.items():
        actual={d['_id']:digest(d) for d in db[n].find()}; disjoint &= not bool(seen.intersection(actual)); seen.update(actual); exact &= actual==expected[i]
        results.append([table,centers[i],n,len(expected[i]),len(actual),actual==expected[i]])
    return {'source_count':sum(map(len,expected.values())),'reconstructed_count':len(seen),'disjoint':disjoint,'complete_and_exact':exact}
checks={}
checks['horizontal']=horizontal('requests','RequestID','SELECT * FROM EmergencyRequests')
checks['derived']=horizontal('items','RequestItemID','SELECT i.*,r.CenterID AS FragmentCenter FROM RequestItems i JOIN EmergencyRequests r ON i.RequestID=r.RequestID',True)
for n in ['resource_identity','resource_financial']: db[n].delete_many({})
source={}; a=[]; b=[]
for d in rows('SELECT * FROM Resources'):
    k=d['ResourceID']; source[k]=digest(d)
    a.append({'_id':k,**{x:d[x] for x in ['ResourceID','CategoryID','ResourceName','UnitOfMeasure','IsPerishable']}})
    b.append({'_id':k,'ResourceID':k,'UnitCost':d['UnitCost']})
if a: db.resource_identity.insert_many(a); db.resource_financial.insert_many(b)
left={d.pop('_id'):d for d in db.resource_identity.find()}; right={d.pop('_id'):d for d in db.resource_financial.find()}
reconstructed={k:digest({**left[k],**right[k]}) for k in left.keys() & right.keys()}
checks['vertical']={'source_count':len(source),'reconstructed_count':len(reconstructed),'complete_and_exact':source==reconstructed,'nonkey_attributes_disjoint':not bool((set(a[0])-{'_id','ResourceID'}) & (set(b[0])-{'_id','ResourceID'})),'keys_match':left.keys()==right.keys()}
for n,docs in [('resource_identity',left),('resource_financial',right)]: results.append(['resources','replicated',n,len(source),len(docs),set(docs)==set(source)])
with (p/'fragment_counts.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['table','logical_site','collection','expected','actual','match']);w.writerows(results)
(p/'checks.json').write_text(json.dumps(checks,indent=2)); print(json.dumps(checks,indent=2))
(p/'deployment.txt').write_text('Logical fragments in a single three-member replica set; all collections replicated to all members. SQL datetime values encoded as ISO strings to preserve precision. No physical sharding. Experimental collections replaced on rerun.\n')
with zipfile.ZipFile('fragmentation_results.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in p.iterdir(): z.write(f,f.name)
    z.write(__file__,Path(__file__).name)
cur.close();sql.close();c.close();print('Created fragmentation_results.zip')
