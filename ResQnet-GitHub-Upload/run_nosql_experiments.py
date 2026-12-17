from pymongo import MongoClient
from pathlib import Path
from datetime import datetime, timezone
from time import perf_counter
import json, zipfile
from bson import json_util

client=MongoClient('mongodb://localhost:27018,localhost:27019,localhost:27020/?replicaSet=ResQNetRS',serverSelectionTimeoutMS=15000)
client.admin.command('ping')
p=Path('evidence/nosql'); p.mkdir(parents=True,exist_ok=True)
col=client.ResQNetNoSQLLab.incidents
col.delete_many({'experiment':'crud_v1'})
results=[]
def test(name,fn,check):
    start=perf_counter()
    try:
        value=fn(); passed=bool(check(value)); error=None
    except Exception as e:
        value=None; passed=False; error=str(e)
    results.append({'test':name,'elapsed_ms':round((perf_counter()-start)*1000,3),'passed':passed,'result':value,'error':error})
    print(name, 'PASS' if passed else 'FAIL')
base={'experiment':'crud_v1','request_id':'LAB-001'}
test('Create',lambda:col.insert_one({**base,'center':'Lahore','priority':5,'status':'Pending','items':[{'resource':'Generator','quantity':7}],'created_at':datetime.now(timezone.utc)}).acknowledged,lambda x:x)
test('Read',lambda:col.find_one(base),lambda x:x and x['items'][0]['quantity']==7)
test('Update',lambda:col.update_one(base,{'$set':{'status':'Allocated'}}).modified_count,lambda x:x==1)
test('Verify update',lambda:col.find_one(base),lambda x:x and x['status']=='Allocated')
test('Delete',lambda:col.delete_one(base).deleted_count,lambda x:x==1)
test('Verify deletion',lambda:col.count_documents(base),lambda x:x==0)
db=client.ResQNetFragments
queries={
 'critical_requests':('requests_1',[{'$match':{'Priority':{'$gte':4}}},{'$sort':{'Priority':-1,'_id':1}},{'$limit':10}]),
 'demand_by_resource':('items_2',[{'$group':{'_id':'$ResourceID','total_quantity':{'$sum':'$QuantityRequested'},'item_count':{'$sum':1}}},{'$sort':{'total_quantity':-1,'_id':1}},{'$limit':10}]),
 'request_status_summary':('requests_3',[{'$group':{'_id':'$Status','count':{'$sum':1}}},{'$sort':{'count':-1,'_id':1}}])}
# Resolve actual field casing and snake_case from stored documents.
def resolve(doc,name):
    norm=lambda s:s.replace('_','').lower()
    for k in doc:
        if norm(k)==norm(name): return k
    if name in ('ResourceID','RequestID') and '_id' in doc and name=='RequestID': return '_id'
    raise KeyError(f'Missing {name}; available fields: {list(doc)}')
for name,(collection,pipeline) in queries.items():
    c=db[collection]
    try:
        sample=c.find_one() or {}
        fields={'critical_requests':['Priority'],'demand_by_resource':['ResourceID','QuantityRequested'],'request_status_summary':['Status']}[name]
        mapping={f:resolve(sample,f) for f in fields}
        def remap(x):
            if isinstance(x,dict): return {mapping.get(k,k):remap(v) for k,v in x.items()}
            if isinstance(x,list): return [remap(v) for v in x]
            if isinstance(x,str) and x.startswith('$') and x[1:] in mapping:return '$'+mapping[x[1:]]
            return x
        pipeline=remap(pipeline)
        test(name,lambda:list(c.aggregate(pipeline)),lambda x:len(x)>0 and all(r.get('_id') is not None for r in x))
        results[-1]['pipeline']=pipeline; results[-1]['collection']=collection
    except Exception as e:
        results.append({'test':name,'passed':False,'error':str(e)})
(p/'results.json').write_text(json_util.dumps(results,indent=2),encoding='utf-8')
with zipfile.ZipFile('nosql_results.zip','w',zipfile.ZIP_DEFLATED) as z:
    z.write(p/'results.json','results.json'); z.write(__file__,Path(__file__).name)
print('Passed:',sum(r['passed'] for r in results),'/',len(results))
print('Created nosql_results.zip')
client.close()
