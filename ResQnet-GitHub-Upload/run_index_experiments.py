"""Run from ResQNet root. Uses temporary tables for destructive experiments."""
import csv, shutil, time, statistics, hashlib
from pathlib import Path
from run_optimization import execute, get_connection, ORIGINAL, REWRITTEN
OUT=Path('evidence/index_experiments'); OUT.mkdir(parents=True,exist_ok=True)
conn=get_connection(); conn.autocommit=True

def sql(q):
    c=conn.cursor()
    try:
        c.execute('SET STATISTICS XML OFF; SET STATISTICS IO OFF; SET STATISTICS TIME OFF; SET NOCOUNT ON;')
        c.execute(q)
        while not c.description:
            if not c.nextset(): return [],[]
        return [d[0] for d in c.description],[tuple(r) for r in c.fetchall()]
    finally: c.close()

def save(name, headers, rows):
    with (OUT/(name+'.csv')).open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(headers);w.writerows(rows)

def measure(name,q):
    execute(conn,q); results=[]
    for i in range(5):
        rows,m,msg,_=execute(conn,q);results.append(m)
        (OUT/f'{name}_{i+1}.txt').write_text(msg,encoding='utf-8')
    _,_,_,plans=execute(conn,q,True)
    for i,p in enumerate(plans): (OUT/f'{name}_{i+1}.sqlplan').write_text(p,encoding='utf-8')
    return [name]+[statistics.median([r[k] for r in results if r[k] is not None]) if any(r[k] is not None for r in results) else None for k in ['CPU_ms','Server_Elapsed_ms','Client_Elapsed_ms','Logical_Reads','Output_Rows']]

def main():
    assert sql('SELECT DB_NAME()')[1][0][0]=='ResQNet'
    h,r=sql("""SELECT OBJECT_NAME(p.object_id) TableName,i.name,p.index_depth,p.index_level,p.page_count,p.record_count,p.avg_page_space_used_in_percent,CASE WHEN p.index_level>0 THEN CAST(p.record_count*1.0/NULLIF(p.page_count,0) AS decimal(18,2)) END AS ApproxPointersPerInternalPage FROM sys.dm_db_index_physical_stats(DB_ID(),NULL,NULL,NULL,'DETAILED') p JOIN sys.indexes i ON p.object_id=i.object_id AND p.index_id=i.index_id WHERE i.name IN ('IX_Requests_Center','IX_Requests_Overdue','IX_Requests_Status_Center','IX_Shipments_Status_Delivery') AND p.alloc_unit_type_desc='IN_ROW_DATA'""");save('btree_structure',h,r)
    print('B-tree structure saved',flush=True)
    # Same data, same projections, explicit access paths for controlled comparisons.
    sql('SELECT CAST(RequestID AS INT) AS RequestID, CenterID, RequiredBy, Priority INTO #Access FROM dbo.EmergencyRequests; CREATE UNIQUE CLUSTERED INDEX CX_Access ON #Access(RequestID); CREATE INDEX IX_Access_Date ON #Access(RequiredBy,RequestID) INCLUDE(CenterID,Priority);')
    tests={
      'equality_scan':'SELECT RequestID,CenterID,Priority FROM #Access WITH(INDEX(0)) WHERE RequestID=50000',
      'equality_btree':'SELECT RequestID,CenterID,Priority FROM #Access WITH(INDEX(CX_Access),FORCESEEK) WHERE RequestID=50000',
      'range_scan':"SELECT RequestID,CenterID,Priority FROM #Access WITH(INDEX(0)) WHERE RequiredBy >= '2026-11-01' AND RequiredBy < '2026-12-01'",
      'range_btree':"SELECT RequestID,CenterID,Priority FROM #Access WITH(INDEX(IX_Access_Date),FORCESEEK) WHERE RequiredBy >= '2026-11-01' AND RequiredBy < '2026-12-01'",
      'ordered_scan':'SELECT TOP 100 RequestID,RequiredBy FROM #Access WITH(INDEX(0)) ORDER BY RequiredBy,RequestID',
      'ordered_btree':'SELECT TOP 100 RequestID,RequiredBy FROM #Access WITH(INDEX(IX_Access_Date)) ORDER BY RequiredBy,RequestID'}
    results=[]
    for n,q in tests.items(): print(n,flush=True);results.append(measure(n,q))
    save('access_patterns',['Test','CPU_ms','Server_ms','Client_ms','Reads','Rows'],results)
    # Hash partition simulation in Python, not a native SQL Server hash index.
    _,rows=sql('SELECT RequestID,CenterID,Priority FROM #Access'); buckets=[[] for _ in range(1024)]
    for r in rows: buckets[r[0]%1024].append(r)
    key=50000; target=[r for r in rows if r[0]==key]; found=[r for r in buckets[key%1024] if r[0]==key];assert target==found
    save('hash_partition_simulation',['Rows','Buckets','MinBucket','MaxBucket','EqualityCandidates','RangeCandidates','Equivalent'],[(len(rows),len(buckets),min(map(len,buckets)),max(map(len,buckets)),len(buckets[key%1024]),len(rows),True)])
    # Explicitly disable automatic recomputation for a controlled stale histogram.
    sql('SELECT RequestID,Priority INTO #Stats FROM #Access; CREATE STATISTICS S_Priority ON #Stats(Priority) WITH FULLSCAN,NORECOMPUTE; UPDATE #Stats SET Priority=5 WHERE RequestID%10<>0;')
    q='SELECT COUNT(*) FROM #Stats WHERE Priority=5 OPTION(RECOMPILE)'
    stats=[measure('stale_statistics',q)]
    sql('UPDATE STATISTICS #Stats S_Priority WITH FULLSCAN,NORECOMPUTE;')
    stats.append(measure('updated_statistics',q));save('statistics_comparison',['Test','CPU_ms','Server_ms','Client_ms','Reads','Rows'],stats)
    # Paired insert benchmark on isolated copies, same 10k source rows each time.
    sql('SELECT TOP (0) CAST(RequestID AS INT) AS RequestID,CenterID,RequiredBy,Priority INTO #WriteA FROM #Access; SELECT TOP (0) CAST(RequestID AS INT) AS RequestID,CenterID,RequiredBy,Priority INTO #WriteB FROM #Access; CREATE UNIQUE CLUSTERED INDEX CX_A ON #WriteA(RequestID); CREATE UNIQUE CLUSTERED INDEX CX_B ON #WriteB(RequestID); CREATE INDEX IX_B ON #WriteB(RequiredBy,RequestID) INCLUDE(CenterID,Priority);')
    writes=[]
    for i in range(6):
        for table in (['#WriteA','#WriteB'] if i%2==0 else ['#WriteB','#WriteA']):
            sql('TRUNCATE TABLE '+table)
            start=time.perf_counter();sql('INSERT INTO '+table+' SELECT TOP (10000) RequestID,CenterID,RequiredBy,Priority FROM #Access ORDER BY RequestID');elapsed=(time.perf_counter()-start)*1000
            if i: writes.append((i,table,elapsed,sql('SELECT COUNT(*) FROM '+table)[1][0][0]))
    save('write_overhead',['Run','Table','Client_ms','Rows'],writes)
    print('All experiments finished',flush=True)
try: main()
finally: conn.close()
shutil.make_archive('index_experiment_results','zip',OUT)
print('Upload index_experiment_results.zip')
