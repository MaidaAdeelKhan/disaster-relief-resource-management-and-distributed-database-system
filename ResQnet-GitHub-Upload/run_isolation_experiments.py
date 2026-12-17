import csv, time, zipfile, uuid
from pathlib import Path
import pyodbc
from config.db_connection import get_connection
out=Path('evidence/isolation'); out.mkdir(parents=True,exist_ok=True)
name='##ResQIsolation_'+uuid.uuid4().hex[:12]
a=get_connection(); b=get_connection(); a.autocommit=True; b.autocommit=True
rows=[]
def q(c,s):
    cur=c.cursor(); cur.execute(s)
    result=cur.fetchall() if cur.description else []
    cur.close(); return result

def record(test,level,first,second,expected,start):
    rows.append([test,level,first,second,expected,round((time.perf_counter()-start)*1000,2),'PASS' if second==expected else 'FAIL']); print(rows[-1],flush=True)
def read(c,where='ID=1',expr='Stock'):
    return q(c,f'SELECT {expr} FROM {name} WITH (READCOMMITTEDLOCK) WHERE {where}')[0][0]
def scalar(c,expr='Stock',where='ID=1'):
    return q(c,f'SELECT {expr} FROM {name} WHERE {where}')[0][0]
def rollback(c):
    q(c,'IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION')
def reset():
    for c in (a,b):
        rollback(c); q(c,'SET TRANSACTION ISOLATION LEVEL READ COMMITTED; SET LOCK_TIMEOUT 1500; SET XACT_ABORT OFF;')
    q(a,f'DELETE FROM {name}; INSERT INTO {name} VALUES (1,100),(2,50)')
def attempt(c,sql):
    try: q(c,sql); return 'completed'
    except pyodbc.Error as e:
        if '1222' in str(e): return 'blocked (1222)'
        raise
try:
    q(a,f'CREATE TABLE {name}(ID int PRIMARY KEY, Stock int NOT NULL)')
    for level in ['READ UNCOMMITTED','READ COMMITTED']:
        reset(); start=time.perf_counter(); q(a,'BEGIN TRANSACTION'); q(a,f'UPDATE {name} SET Stock=70 WHERE ID=1'); q(b,f'SET TRANSACTION ISOLATION LEVEL {level}')
        try: value=scalar(b) if level=='READ UNCOMMITTED' else read(b)
        except pyodbc.Error as e:
            if '1222' not in str(e): raise
            value='blocked (1222)'
        record('Dirty read',level,100,value,70 if level=='READ UNCOMMITTED' else 'blocked (1222)',start); rollback(a)
    for level in ['READ COMMITTED','REPEATABLE READ']:
        reset(); start=time.perf_counter(); q(a,f'SET TRANSACTION ISOLATION LEVEL {level}; BEGIN TRANSACTION'); first=read(a) if level=='READ COMMITTED' else scalar(a)
        result=attempt(b,f'UPDATE {name} SET Stock=80 WHERE ID=1'); second=(read(a) if level=='READ COMMITTED' else scalar(a))
        record('Nonrepeatable read',level,first,second,80 if level=='READ COMMITTED' else 100,start); record('Concurrent update',level,first,result,'completed' if level=='READ COMMITTED' else 'blocked (1222)',start); rollback(a)
    for level in ['REPEATABLE READ','SERIALIZABLE']:
        reset(); start=time.perf_counter(); q(a,f'SET TRANSACTION ISOLATION LEVEL {level}; BEGIN TRANSACTION'); first=scalar(a,'COUNT(*)','ID BETWEEN 1 AND 10'); result=attempt(b,f'INSERT INTO {name} VALUES (3,20)'); second=scalar(a,'COUNT(*)','ID BETWEEN 1 AND 10'); record('Phantom read',level,first,second,3 if level=='REPEATABLE READ' else 2,start); record('Concurrent insert',level,first,result,'completed' if level=='REPEATABLE READ' else 'blocked (1222)',start); rollback(a)
finally:
    for c in (a,b):
        try: rollback(c)
        except Exception: pass
    try: q(a,f'DROP TABLE IF EXISTS {name}')
    finally: a.close(); b.close()
    with (out/'results.csv').open('w',newline='') as f:
        w=csv.writer(f); w.writerow(['Test','Isolation','First','Observed','Expected','Elapsed_ms_including_lock_wait','Result']); w.writerows(rows)
    with zipfile.ZipFile('isolation_results.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.write(out/'results.csv','results.csv'); z.write(__file__,Path(__file__).name)
print('Created isolation_results.zip')
