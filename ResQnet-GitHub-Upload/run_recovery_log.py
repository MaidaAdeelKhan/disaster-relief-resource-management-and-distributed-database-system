"""Logical WAL recovery simulation and real SQL Server checkpoint observation."""
import csv,json,zipfile
from pathlib import Path
from config.db_connection import get_connection
p=Path('evidence/recovery_log'); p.mkdir(parents=True,exist_ok=True)
log=[]; state=dict(A=100,B=100,C=100,D=100,E=100,F=100); initial=state.copy()
def record(t,op,key='',value=None):
    before=state.get(key) if key else None
    log.append(dict(LSN=len(log)+1,Transaction=t,Operation=op,Item=key,Before=before,After=value))
    if op=='UPDATE': state[key]=value
for t,k in [(1,'A'),(2,'B'),(3,'C')]:
    record(t,'BEGIN'); record(t,'UPDATE',k,90+t)
    if t!=3: record(t,'COMMIT')
record(0,'CHECKPOINT'); checkpoint=state.copy(); checkpoint_lsn=len(log)
for t,k in [(4,'D'),(5,'E'),(6,'F')]:
    record(t,'BEGIN'); record(t,'UPDATE',k,90+t)
    if t!=6: record(t,'COMMIT')
record(0,'CRASH')
# Simplified steal/no-force example: checkpoint flushes all pages; post-checkpoint pages not flushed.
committed={r['Transaction'] for r in log if r['Operation']=='COMMIT'}
recovered=checkpoint.copy(); actions=[]
for r in log[checkpoint_lsn:]:
    if r['Operation']=='UPDATE':
        recovered[r['Item']]=r['After']; actions.append(['REDO',r['LSN'],r['Transaction'],r['Item'],r['After']])
for r in reversed(log):
    if r['Operation']=='UPDATE' and r['Transaction'] not in committed:
        recovered[r['Item']]=r['Before']; actions.append(['UNDO',r['LSN'],r['Transaction'],r['Item'],r['Before']])
expected=initial.copy()
for r in log:
    if r['Operation']=='UPDATE' and r['Transaction'] in committed: expected[r['Item']]=r['After']
with (p/'logical_log.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(log[0])); w.writeheader(); w.writerows(log)
with (p/'recovery_actions.csv').open('w',newline='') as f:
    w=csv.writer(f); w.writerow(['Action','LSN','Transaction','Item','Value']); w.writerows(actions)
(p/'simulation.json').write_text(json.dumps(dict(initial=initial,checkpoint=checkpoint,crash_memory=state,recovered=recovered,expected=expected,passed=recovered==expected,assumptions='Logical WAL model; disjoint items; checkpoint flushes all pages; post-checkpoint pages not flushed; not SQL Server internal log or crash.'),indent=2))
conn=get_connection(); conn.autocommit=True; cur=conn.cursor(); observations={}
try:
    for label,q in [('database','SELECT DB_NAME(), recovery_model_desc, log_reuse_wait_desc FROM sys.databases WHERE database_id=DB_ID()'),('before','SELECT * FROM sys.dm_db_log_space_usage'),('checkpoint','CHECKPOINT'),('after','SELECT * FROM sys.dm_db_log_space_usage')]:
        try:
            cur.execute(q); observations[label]={'columns':[x[0] for x in cur.description],'rows':[list(r) for r in cur.fetchall()]} if cur.description else {'executed':True}
        except Exception as e: observations[label]={'error':str(e)}
finally: conn.close()
(p/'sql_checkpoint.json').write_text(json.dumps(observations,indent=2,default=str))
with zipfile.ZipFile('recovery_log_results.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in p.iterdir(): z.write(f,f.name)
    z.write(__file__,Path(__file__).name)
print('Simulation:', 'PASS' if recovered==expected else 'FAIL'); print('Created recovery_log_results.zip')
