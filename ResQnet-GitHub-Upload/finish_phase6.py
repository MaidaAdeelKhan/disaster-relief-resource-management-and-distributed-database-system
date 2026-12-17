"""Read-only production queries; candidate index experiment uses session-local tables."""
from pathlib import Path
from collections import Counter
import re, shutil, time
import pandas as pd
from run_optimization import ORIGINAL, REWRITTEN, execute, get_connection
OUT=Path('evidence/phase6_final'); OUT.mkdir(parents=True,exist_ok=True)
conn=get_connection(); conn.autocommit=True

def sql(q):
    c=conn.cursor()
    try:
        c.execute('SET STATISTICS XML OFF; SET STATISTICS IO OFF; SET STATISTICS TIME OFF; SET NOCOUNT ON;')
        c.execute(q)
        return [tuple(r) for r in c.fetchall()] if c.description else []
    finally: c.close()

def no_extra(q):
    # Exclude candidate indexes on the two affected tables without dropping them.
    return re.sub(r'\b(FROM|JOIN)\s+(?:dbo\.)?(EmergencyRequests|Shipments)\b(?:\s+(?:er|s)\b)?',lambda m:m.group(0)+' WITH (INDEX(1))',q,flags=re.I)

def measure(name,q):
    execute(conn,q)
    for n in range(1,6):
        rows,m,msg,_=execute(conn,q)
        raw.append(dict(Test=name,Run=n,**m))
        (OUT/f'{name}_{n}.txt').write_text(msg,encoding='utf-8')
    _,_,_,plans=execute(conn,q,True)
    for n,p in enumerate(plans): (OUT/f'{name}_{n+1}.sqlplan').write_text(p,encoding='utf-8')
    print(name,'finished',flush=True)
    return Counter(rows)

raw=[]; checks=[]; writes=[]
try:
    assert sql('SELECT DB_NAME()')[0][0]=='ResQNet'
    for key in ORIGINAL:
        a=measure(key+'_original_clustered',no_extra(ORIGINAL[key]))
        b=measure(key+'_rewritten_clustered',no_extra(REWRITTEN[key]))
        checks.append((key,a==b)); assert a==b,key
    # Candidate: standalone Priority index, on an isolated copy of requests.
    sql('SELECT CAST(RequestID AS int) RequestID, CenterID, AreaID, Priority, RequestDate, RequiredBy, Status INTO #Candidate FROM dbo.EmergencyRequests; CREATE UNIQUE CLUSTERED INDEX CX_Candidate ON #Candidate(RequestID);')
    q=re.sub(r'\bEmergencyRequests\b','#Candidate',REWRITTEN['Q4'])
    a=measure('candidate_absent',q)
    sql('CREATE INDEX IX_Candidate_Priority ON #Candidate(Priority);')
    b=measure('candidate_present',q)
    checks.append(('candidate_Q4',a==b)); assert a==b
    for t in ['#WriteA','#WriteB']:
        sql(f'SELECT TOP (0) CAST(RequestID AS int) RequestID, CenterID, AreaID, Priority, RequestDate, RequiredBy, Status INTO {t} FROM #Candidate; CREATE UNIQUE CLUSTERED INDEX CX_Write ON {t}(RequestID);')
    sql('CREATE INDEX IX_Candidate_Priority ON #WriteB(Priority);')
    for n in range(6):
        for t in (['#WriteA','#WriteB'] if n%2==0 else ['#WriteB','#WriteA']):
            sql('TRUNCATE TABLE '+t)
            start=time.perf_counter(); sql('INSERT INTO '+t+' SELECT TOP (10000) * FROM #Candidate ORDER BY RequestID'); ms=(time.perf_counter()-start)*1000
            count=sql('SELECT COUNT(*) FROM '+t)[0][0]; assert count==10000
            if n: writes.append((n,t,ms,count))
    df=pd.DataFrame(raw); df.to_csv(OUT/'raw.csv',index=False)
    summary=df.groupby('Test').median(numeric_only=True).drop(columns='Run'); summary.to_csv(OUT/'medians.csv')
    pd.DataFrame(checks,columns=['Test','Equivalent']).to_csv(OUT/'equivalence.csv',index=False)
    w=pd.DataFrame(writes,columns=['Run','Table','Client_ms','Rows']); w.to_csv(OUT/'candidate_writes.csv',index=False)
    print(summary.to_string()); print(w.groupby('Table').Client_ms.median())
finally: conn.close()
shutil.make_archive('phase6_final_results','zip',OUT)
print('Upload phase6_final_results.zip')
