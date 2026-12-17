"""Read-only mixed workload benchmark. Run from ResQNet project root."""
import csv, json, time, random, statistics, zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from backend import service as db
from pymongo import MongoClient
OUT=Path('evidence/final_load'); OUT.mkdir(parents=True,exist_ok=True)
OPS=[('overview',lambda:db.overview()),('center_summary',lambda:db.center_summary()),('inventory',lambda:db.inventory()),('critical_requests',lambda:db.requests(5)),('request_items',lambda:db.request_items(100000)),('eligible_batches',lambda:db.eligible_batches(199993)),('shipments',lambda:db.shipments()),('mongo_read',None)]
def run(op,client,scheduled):
    name,fn=op; start=time.perf_counter(); error=''
    try:
        if fn is None: client.ResQNet.replication_test.find_one({})
        else: fn()
    except Exception as e: error=str(e)
    end=time.perf_counter()
    return {'operation':name,'queue_ms':round((start-scheduled)*1000,3),'service_ms':round((end-start)*1000,3),'response_ms':round((end-scheduled)*1000,3),'success':not error,'error':error}
def p95(v): return sorted(v)[max(0,__import__('math').ceil(.95*len(v))-1)] if v else None
rows=[]; summaries=[]
with MongoClient(db.URI,serverSelectionTimeoutMS=3000,socketTimeoutMS=5000) as client:
    client.admin.command('ping'); db.overview()
    for rate in (8,24):
        rng=random.Random(1); workload=[]
        for _ in range(rate*15//8):
            group=OPS.copy(); rng.shuffle(group); workload.extend(group)
        workload=workload[:rate*15]; start=time.perf_counter(); futures=[]
        with ThreadPoolExecutor(max_workers=12) as pool:
            for i,op in enumerate(workload):
                due=start+i/rate; time.sleep(max(0,due-time.perf_counter())); futures.append(pool.submit(run,op,client,due))
            result=[f.result() for f in futures]
        elapsed=time.perf_counter()-start
        for r in result: r['offered_ops_s']=rate
        rows.extend(result)
        for name in ['ALL']+[x[0] for x in OPS]:
            group=[r for r in result if name=='ALL' or r['operation']==name]; ok=[r for r in group if r['success']]; v=[r['response_ms'] for r in ok]
            summaries.append(dict(offered_ops_s=rate,operation=name,attempts=len(group),successes=len(ok),errors=len(group)-len(ok),median_ms=round(statistics.median(v),3) if v else None,p95_ms=p95(v),achieved_ops_s=round(len(ok)/elapsed,3),elapsed_s=round(elapsed,3)))
        print(rate,'ops/s:',summaries[-9],flush=True)
for name,data in [('raw.csv',rows),('summary.csv',summaries)]:
    with (OUT/name).open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
(OUT/'method.json').write_text(json.dumps({'utc':datetime.now(timezone.utc).isoformat(),'assumed_peak_ops_s':8,'stress_ops_s':24,'duration_per_stage_s':15,'workers':12,'seed':1,'limitations':'Read-only service-layer workload, not browser or mixed write load; one local host; no production peak measurement; queue time included; no deliberate site failure in this script.'},indent=2))
with zipfile.ZipFile('final_load_results.zip','w',zipfile.ZIP_DEFLATED) as z:
    for p in OUT.iterdir(): z.write(p,p.name)
print('Created final_load_results.zip')
