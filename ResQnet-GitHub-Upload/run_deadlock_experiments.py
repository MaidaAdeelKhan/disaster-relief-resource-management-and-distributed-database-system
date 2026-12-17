import csv, time, uuid, zipfile, threading
from pathlib import Path
import pyodbc
from config.db_connection import get_connection
out=Path('evidence/deadlocks'); out.mkdir(parents=True,exist_ok=True)
name='##ResQDeadlock_'+uuid.uuid4().hex[:12]
def conn():
    c=get_connection(); c.autocommit=True; return c
def q(c,s):
    cur=c.cursor()
    try:
        cur.execute(s)
        return cur.fetchall() if cur.description else []
    finally: cur.close()
owner=conn(); results=[]
try:
    q(owner,f'CREATE TABLE {name}(ID int PRIMARY KEY, Stock int NOT NULL); INSERT INTO {name} VALUES(1,100),(2,100)')
    for mode in ['Opposite order','Consistent order']:
        q(owner,f'UPDATE {name} SET Stock=100')
        barrier=threading.Barrier(2); ready=threading.Event(); records=[]
        def worker(i):
            c=None; start=time.perf_counter(); status='ERROR'; detail=''
            try:
                c=conn(); q(c,'SET LOCK_TIMEOUT 15000; SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL READ COMMITTED;'); q(c,'SET DEADLOCK_PRIORITY '+('LOW' if i==2 else 'NORMAL'))
                first,second=(2,1) if mode=='Opposite order' and i==2 else (1,2)
                if mode=='Consistent order' and i==2:
                    if not ready.wait(10): raise RuntimeError('First worker did not acquire lock')
                q(c,'BEGIN TRANSACTION'); q(c,f'UPDATE {name} WITH (ROWLOCK) SET Stock=Stock+1 WHERE ID={first}')
                if mode=='Opposite order': barrier.wait(10)
                elif i==1: ready.set(); time.sleep(.5)
                q(c,f'UPDATE {name} WITH (ROWLOCK) SET Stock=Stock-1 WHERE ID={second}'); q(c,'COMMIT TRANSACTION'); status='COMMITTED'
            except Exception as e:
                detail=str(e); status='DEADLOCK VICTIM' if '1205' in detail else 'ERROR'
            finally:
                if c is not None:
                    try: q(c,'IF @@TRANCOUNT>0 ROLLBACK TRANSACTION')
                    finally: c.close()
                records.append([mode,i,status,round((time.perf_counter()-start)*1000,2),detail])
        threads=[threading.Thread(target=worker,args=(i,)) for i in (1,2)]
        for t in threads:t.start()
        for t in threads:t.join()
        stocks=[int(r[0]) for r in q(owner,f'SELECT Stock FROM {name} ORDER BY ID')]
        expected=['COMMITTED','DEADLOCK VICTIM'] if mode=='Opposite order' else ['COMMITTED','COMMITTED']
        passed=sorted(r[2] for r in records)==sorted(expected) and sum(stocks)==200
        for r in sorted(records,key=lambda r:r[1]): results.append(r+[str(stocks),'PASS' if passed else 'FAIL']); print(results[-1])
finally:
    try:q(owner,f'DROP TABLE IF EXISTS {name}')
    finally:owner.close()
with (out/'deadlocks.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['Mode','Transaction','Outcome','Elapsed_ms','Error','Final stocks','Experiment result']);w.writerows(results)
with zipfile.ZipFile('deadlock_results.zip','w',zipfile.ZIP_DEFLATED) as z:
    z.write(out/'deadlocks.csv','deadlocks.csv');z.write(__file__,Path(__file__).name)
print('Created deadlock_results.zip')
