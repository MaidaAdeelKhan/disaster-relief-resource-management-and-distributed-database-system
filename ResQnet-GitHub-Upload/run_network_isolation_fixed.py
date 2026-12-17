import socket, threading, time, json, zipfile, uuid
from pathlib import Path
from pymongo import MongoClient, WriteConcern
from pymongo.errors import PyMongoError

URI='mongodb://localhost:27018,localhost:27019,localhost:27020/?replicaSet=ResQNetRS'
run_id=str(uuid.uuid4())
cluster=MongoClient(URI,serverSelectionTimeoutMS=10000)
cluster.admin.command('ping')
primary=cluster.primary
if not primary: raise RuntimeError('No primary available')
class Proxy:
    def __init__(self):
        self.listener=socket.socket(); self.listener.bind(('127.0.0.1',0)); self.listener.listen(); self.listener.settimeout(.2)
        self.port=self.listener.getsockname()[1]; self.stop=threading.Event(); self.lock=threading.Lock(); self.pairs=[]
        threading.Thread(target=self.accept,daemon=True).start()
    def accept(self):
        while not self.stop.is_set():
            try: a,_=self.listener.accept()
            except socket.timeout: continue
            except OSError: break
            try: b=socket.create_connection(("127.0.0.1",primary[1]),timeout=5); b.settimeout(None); a.settimeout(None)
            except OSError: a.close(); continue
            with self.lock:
                if self.stop.is_set(): a.close(); b.close(); break
                self.pairs.extend([a,b])
            for x,y in [(a,b),(b,a)]: threading.Thread(target=self.pipe,args=(x,y),daemon=True).start()
    def pipe(self,a,b):
        try:
            while not self.stop.is_set():
                data=a.recv(65536)
                if not data: break
                b.sendall(data)
        except OSError: pass
        finally:
            for s in (a,b):
                try: s.shutdown(socket.SHUT_RDWR)
                except OSError: pass
                s.close()
    def close(self):
        self.stop.set(); self.listener.close()
        with self.lock:
            for s in self.pairs:
                try: s.shutdown(socket.SHUT_RDWR)
                except OSError: pass
                s.close()

def client(port):
    return MongoClient(f'mongodb://127.0.0.1:{port}/?directConnection=true',serverSelectionTimeoutMS=8000,connectTimeoutMS=5000,socketTimeoutMS=10000,retryWrites=False)
rows=[]
def test(label,fn,expected):
    t=time.perf_counter()
    try: result=fn(); ok=True; detail=str(result)
    except (PyMongoError, RuntimeError) as e: ok=False; detail=f'{type(e).__name__}: {e}'
    rows.append(dict(test=label,success=ok,expected_success=expected,passed=ok==expected,elapsed_ms=round((time.perf_counter()-t)*1000,3),detail=detail)); print(label, 'PASS' if ok==expected else 'FAIL')
def col(c): return c.ResQNetNetworkLab.events.with_options(write_concern=WriteConcern(w='majority',wtimeout=5000))
def read(c):
    d=col(c).find_one({'_id':run_id+'-before'})
    if d is None: raise RuntimeError('Expected record missing')
    return d
p=Proxy(); c=client(p.port)
try:
    test('Connected write',lambda:col(c).insert_one({'_id':run_id+'-before','quantity':100}).acknowledged,True)
    test('Connected read',lambda:read(c),True)
    if not all(r['passed'] for r in rows): print('WARNING: connected baseline failed; isolation results cannot establish causality')
    p.close()
    test('Disconnected read',lambda:read(c),False)
    test('Disconnected write',lambda:col(c).insert_one({'_id':run_id+'-offline'}).acknowledged,False)
    test('Independent cluster access during isolation',lambda:cluster.admin.command('ping'),True)
    status=cluster.admin.command('replSetGetStatus')
    members=[{k:m[k] for k in ('name','health','stateStr')} for m in status['members']]
finally: c.close(); p.close()
p=Proxy(); c=client(p.port)
try:
    test('Restored read',lambda:read(c),True)
    test('Restored write',lambda:col(c).insert_one({'_id':run_id+'-after','quantity':25}).acknowledged,True)
finally: c.close(); p.close()
records=list(col(cluster).find({'_id':{'$in':[run_id+'-before',run_id+'-offline',run_id+'-after']}})); cluster.close()
out=Path('evidence/network_isolation'); out.mkdir(parents=True,exist_ok=True)
(out/'results.json').write_text(json.dumps({'run_id':run_id,'primary':primary,'members_during_isolation':members,'tests':rows,'records':records},indent=2,default=str))
with zipfile.ZipFile('network_isolation_results.zip','w',zipfile.ZIP_DEFLATED) as z:
    z.write(out/'results.json','results.json'); z.write(__file__,Path(__file__).name)
print('Passed:',sum(r['passed'] for r in rows),'/',len(rows))
print('Created network_isolation_results.zip')
