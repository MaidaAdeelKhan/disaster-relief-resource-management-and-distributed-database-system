import csv,time,json,zipfile,uuid
from pathlib import Path
from pymongo import MongoClient,ReadPreference,WriteConcern
from pymongo.errors import PyMongoError
p=Path('evidence/replication_experiments');p.mkdir(parents=True,exist_ok=True)
c=MongoClient('mongodb://localhost:27018,localhost:27019,localhost:27020/?replicaSet=ResQNetRS',serverSelectionTimeoutMS=10000)
c.admin.command('ping')
nodes=[MongoClient(f'mongodb://localhost:{port}/?directConnection=true',read_preference=ReadPreference.SECONDARY_PREFERRED,serverSelectionTimeoutMS=3000) for port in (27018,27019,27020)]
rows=[]; run=uuid.uuid4().hex
try:
 for w in (1,2,3):
  for trial in range(5):
   key=f'{run}-{w}-{trial}'; start=time.perf_counter()
   try:
    c.ResQNetReplication.probes.with_options(write_concern=WriteConcern(w=w,wtimeout=10000)).insert_one({'_id':key,'quantity':100})
    ack=(time.perf_counter()-start)*1000
    seen={}; deadline=time.perf_counter()+10
    while len(seen)<3 and time.perf_counter()<deadline:
     for port,n in zip((27018,27019,27020),nodes):
      if port not in seen:
       try:
        if n.ResQNetReplication.probes.find_one({'_id':key}):seen[port]=(time.perf_counter()-start)*1000
       except PyMongoError:pass
     if len(seen)<3:time.sleep(.01)
    rows.append([w,trial,round(ack,3),*[round(seen[x],3) if x in seen else '' for x in (27018,27019,27020)],len(seen)==3,''])
   except PyMongoError as e:rows.append([w,trial,'','','','',False,str(e)])
   print(rows[-1],flush=True)
 status=c.admin.command('replSetGetStatus')
 (p/'status.json').write_text(json.dumps([{'name':m['name'],'state':m['stateStr'],'health':m['health'],'optimeDate':str(m.get('optimeDate'))} for m in status['members']],indent=2))
finally:
 for n in nodes:n.close()
 c.close()
with (p/'measurements.csv').open('w',newline='') as f:
 out=csv.writer(f);out.writerow(['w','trial','ack_ms','visible_27018_ms','visible_27019_ms','visible_27020_ms','all_visible','error']);out.writerows(rows)
(p/'method.txt').write_text('N=3 replica members. Numeric write concerns 1,2,3; five trials each. Direct member reads, one member per read (R=1), sequential polling after acknowledgement. Visibility times include acknowledgement, network, polling and query overhead; not exact replication lag. No failure injected. Unique probe IDs; original data unchanged. Localhost deployment.')
with zipfile.ZipFile('replication_experiment_results.zip','w',zipfile.ZIP_DEFLATED) as z:
 for f in p.iterdir():z.write(f,f.name)
 z.write(__file__,Path(__file__).name)
print('Created replication_experiment_results.zip')
