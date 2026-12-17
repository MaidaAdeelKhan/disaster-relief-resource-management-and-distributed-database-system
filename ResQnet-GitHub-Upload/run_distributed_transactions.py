import csv,json,time,zipfile
from pathlib import Path
from pymongo import MongoClient
from pymongo.write_concern import WriteConcern
from pymongo.read_concern import ReadConcern
c=MongoClient('mongodb://localhost:27018,localhost:27019,localhost:27020/?replicaSet=ResQNetRS',serverSelectionTimeoutMS=10000)
db=c.ResQNetTxnExperiment
col=db.stock.with_options(write_concern=WriteConcern('majority'))
p=Path('evidence/distributed_transactions');p.mkdir(parents=True,exist_ok=True)
rows=[]
def reset():
    col.replace_one({'_id':'Lahore'},{'_id':'Lahore','quantity':100},upsert=True)
    col.replace_one({'_id':'Multan'},{'_id':'Multan','quantity':50},upsert=True)
def state():return {x['_id']:x['quantity'] for x in col.find({'_id':{'$in':['Lahore','Multan']}})}
for mode in ['commit','abort_after_debit']:
    reset();start=time.perf_counter()
    with c.start_session() as s:
        s.start_transaction(read_concern=ReadConcern('snapshot'),write_concern=WriteConcern('majority'))
        try:
            col.update_one({'_id':'Lahore'},{'$inc':{'quantity':-20}},session=s)
            if mode=='commit':
                col.update_one({'_id':'Multan'},{'$inc':{'quantity':20}},session=s);s.commit_transaction()
            else:s.abort_transaction()
        except Exception:
            if s.in_transaction:s.abort_transaction()
            raise
    a=state();expected={'Lahore':80,'Multan':70} if mode=='commit' else {'Lahore':100,'Multan':50}
    rows.append([mode,a['Lahore'],a['Multan'],round((time.perf_counter()-start)*1000,3),a==expected])
with (p/'actual_transactions.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['mode','lahore','multan','elapsed_ms','passed']);w.writerows(rows)
# Abstract durable-log 2PC model: prepared participants cannot decide independently.
traces=[]
for case in ['success','vote_no','coordinator_crash_before_decision','coordinator_crash_after_commit']:
    votes=['YES','NO' if case=='vote_no' else 'YES','YES']; log=[];states=['PREPARED' if v=='YES' else 'ABORTED' for v in votes]
    log.append({'event':'prepare','votes':votes,'states':states.copy()})
    if case=='coordinator_crash_before_decision':
        log.append({'event':'coordinator unavailable','states':states.copy()});decision='ABORT'
    else:decision='COMMIT' if all(v=='YES' for v in votes) else 'ABORT'
    log.append({'event':'durable coordinator decision (modeled)','decision':decision})
    if case=='coordinator_crash_after_commit':log.append({'event':'coordinator unavailable','states':states.copy()})
    states=['COMMITTED' if decision=='COMMIT' else 'ABORTED']*3
    log.append({'event':'decision delivered after recovery if needed','states':states})
    traces.append({'case':case,'trace':log})
(p/'2pc_simulation.json').write_text(json.dumps(traces,indent=2))
(p/'method.txt').write_text('Actual MongoDB replica-set transactions on isolated documents; not cross-shard 2PC. Explicit abort models application failure, not a process crash. Separate abstract 2PC traces model durable decisions and blocking, not real network failures. Timing includes state verification. No production data changed.')
with zipfile.ZipFile('distributed_transaction_results.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in p.iterdir():z.write(f,f.name)
    z.write(__file__,Path(__file__).name)
print(rows);print('Created distributed_transaction_results.zip');c.close()
