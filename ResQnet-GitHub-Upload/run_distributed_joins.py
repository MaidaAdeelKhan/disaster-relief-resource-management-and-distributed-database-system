import csv, json, time, zipfile, statistics
from collections import Counter
from pathlib import Path
from bson import BSON
from pymongo import MongoClient
from pymongo.read_preferences import ReadPreference

P=Path('evidence/distributed_joins'); P.mkdir(parents=True,exist_ok=True)
clients=[MongoClient(f'mongodb://localhost:{port}/?directConnection=true',read_preference=ReadPreference.SECONDARY_PREFERRED,serverSelectionTimeoutMS=10000) for port in (27018,27019,27020)]
# Direct connections pin each logical site to its designated member.
for c in clients: c.admin.command('ping')
rows=[]; outputs={}
def run(strategy):
    start=time.perf_counter(); count=0; size=0; result=Counter()
    def transfer(d):
        nonlocal count,size
        count+=1; size+=len(BSON.encode(d)); return d
    for i,c in enumerate(clients,1):
        db=c.ResQNetFragments; req=db[f'requests_{i}']; items=db[f'items_{i}']
        if strategy=='centralized':
            keys={d['_id'] for d in map(transfer,req.find({}, {'Priority':1}).batch_size(2000)) if d['Priority']>=4}
            for d in map(transfer,items.find({}, {'_id':0,'RequestID':1,'ResourceID':1,'QuantityRequested':1}).batch_size(2000)):
                if d['RequestID'] in keys: result[d['ResourceID']]+=d['QuantityRequested']
        elif strategy=='semijoin':
            keys=[transfer(d)['_id'] for d in req.find({'Priority':{'$gte':4}},{'_id':1})]
            # One batched scan at the site filters by the returned key set; model keys sent back.
            for k in keys: transfer({'_id':k})
            for d in items.find({'RequestID':{'$in':keys}},{'_id':0,'ResourceID':1,'QuantityRequested':1}).batch_size(2000):
                transfer(d); result[d['ResourceID']]+=d['QuantityRequested']
        else:
            pipeline=[{'$match':{'Priority':{'$gte':4}}},{'$lookup':{'from':f'items_{i}','localField':'RequestID','foreignField':'RequestID','as':'items'}},{'$unwind':'$items'},{'$group':{'_id':'$items.ResourceID','quantity':{'$sum':'$items.QuantityRequested'}}}]
            for d in req.aggregate(pipeline,allowDiskUse=True):
                transfer(d); result[d['_id']]+=d['quantity']
    return result,count,size,(time.perf_counter()-start)*1000
# Index the join key once, outside timing, on the replica-set primary.
with MongoClient('mongodb://localhost:27018,localhost:27019,localhost:27020/?replicaSet=ResQNetRS',serverSelectionTimeoutMS=10000) as primary:
    from pymongo import WriteConcern
    db=primary.get_database('ResQNetFragments',write_concern=WriteConcern(w=3,wtimeout=60000))
    for i in range(1,4): db[f'items_{i}'].create_index('RequestID')
for trial in range(3):
    strategies=['centralized','semijoin','local']; strategies=strategies[trial:]+strategies[:trial]
    for s in strategies:
        result,n,b,ms=run(s); outputs[f'{s}_{trial}']=dict(result); rows.append([trial+1,s,n,b,round(ms,3),len(result)]); print(rows[-1],flush=True)
match=all(v==next(iter(outputs.values())) for v in outputs.values())
with (P/'runs.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['trial','strategy','modeled_documents','modeled_bson_bytes','elapsed_ms','resource_groups']);w.writerows(rows)
with (P/'medians.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['strategy','documents','bson_bytes','median_ms']);
    for s in ['centralized','semijoin','local']:
        r=[x for x in rows if x[1]==s];w.writerow([s,*[statistics.median(x[j] for x in r) for j in (2,3,4)]])
(P/'equivalence.json').write_text(json.dumps({'all_equal':match,'outputs':outputs},indent=2))
(P/'method.txt').write_text('Priority >=4, sum requested quantity by resource. Direct member reads; logical fragments replicated everywhere. BSON payload estimates exclude protocol overhead, count all sites including coordinator and semijoin key round trip. Semijoin uses $in, local uses indexed $lookup and aggregation. Timing includes Python and BSON accounting; no WAN latency. Three rotated trials. Index creation excluded. No physical sharding.')
with zipfile.ZipFile('distributed_join_results.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in P.iterdir(): z.write(f,f.name)
    z.write(__file__,Path(__file__).name)
for c in clients:c.close()
print('All results equal:',match,'\nCreated distributed_join_results.zip')
