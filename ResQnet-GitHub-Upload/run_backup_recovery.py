from config.db_connection import get_connection
from pathlib import Path
from datetime import datetime, timezone
import time, uuid, json, zipfile
p=Path('evidence/backup_recovery'); p.mkdir(parents=True,exist_ok=True)
c=get_connection(); c.autocommit=True; q=c.cursor()
tag=uuid.uuid4().hex[:10]; source='ResQNet_Recovery_'+tag; target=source+'_Restored'; results={}; created=[]
def run(sql):
    q.execute(sql)
    while q.nextset(): pass
def scalar(sql):
    return q.execute(sql).fetchone()[0]
def lit(s): return "N'"+str(s).replace("'","''")+"'"
def now(): return datetime.now(timezone.utc).isoformat()
try:
    run('USE master')
    backupdir=scalar("SELECT CAST(SERVERPROPERTY('InstanceDefaultBackupPath') AS nvarchar(4000))")
    datadir=scalar("SELECT CAST(SERVERPROPERTY('InstanceDefaultDataPath') AS nvarchar(4000))")
    logdir=scalar("SELECT CAST(SERVERPROPERTY('InstanceDefaultLogPath') AS nvarchar(4000))") or datadir
    def path(d,n): return d.rstrip('\\/')+'\\'+n
    bak=path(backupdir,source+'.bak'); trn=path(backupdir,source+'.trn')
    run(f'CREATE DATABASE [{source}]'); created.append(source)
    run(f'ALTER DATABASE [{source}] SET RECOVERY FULL')
    run(f'CREATE TABLE [{source}].dbo.Events (ID int PRIMARY KEY, Quantity int NOT NULL)')
    run(f'INSERT INTO [{source}].dbo.Events VALUES (1,100),(2,50)')
    t=time.perf_counter(); run(f'BACKUP DATABASE [{source}] TO DISK={lit(bak)} WITH INIT, CHECKSUM'); results['full_backup_seconds']=time.perf_counter()-t
    run(f'INSERT INTO [{source}].dbo.Events VALUES (3,25)'); results['last_protected_commit_utc']=now()
    run(f'BACKUP LOG [{source}] TO DISK={lit(trn)} WITH INIT, CHECKSUM'); results['log_backup_completed_utc']=now()
    run(f'INSERT INTO [{source}].dbo.Events VALUES (4,10)'); results['unprotected_commit_utc']=now()
    results['simulated_loss_utc']=now(); results['source_rows']=[list(r) for r in q.execute(f'SELECT * FROM [{source}].dbo.Events ORDER BY ID').fetchall()]
    run(f'RESTORE VERIFYONLY FROM DISK={lit(bak)} WITH CHECKSUM'); run(f'RESTORE VERIFYONLY FROM DISK={lit(trn)} WITH CHECKSUM')
    files=q.execute(f'RESTORE FILELISTONLY FROM DISK={lit(bak)}').fetchall(); moves=[]
    for i,r in enumerate(files):
        d=logdir if r[2]=='L' else datadir; ext='.ldf' if r[2]=='L' else '.mdf'
        moves.append('MOVE '+lit(r[0])+' TO '+lit(path(d,target+str(i)+ext)))
    t=time.perf_counter(); run(f'RESTORE DATABASE [{target}] FROM DISK={lit(bak)} WITH NORECOVERY, CHECKSUM, '+', '.join(moves)); created.append(target)
    run(f'RESTORE LOG [{target}] FROM DISK={lit(trn)} WITH RECOVERY, CHECKSUM')
    results['restored_rows']=[list(r) for r in q.execute(f'SELECT * FROM [{target}].dbo.Events ORDER BY ID').fetchall()]; results['restore_to_verified_read_seconds']=time.perf_counter()-t
    results['lost_committed_rows']=len(results['source_rows'])-len(results['restored_rows']); results['observed_recovery_point_gap_seconds']=(datetime.fromisoformat(results['simulated_loss_utc'])-datetime.fromisoformat(results['last_protected_commit_utc'])).total_seconds()
    results['passed']=results['restored_rows']==[[1,100],[2,50],[3,25]] and results['lost_committed_rows']==1
    results['limitations']='Real full and log backup and restore of isolated small database; simulated loss, no actual server crash; observed RTO excludes detection and provisioning; backup files retained on SQL Server.'
except Exception as e: results['error']=str(e); results['passed']=False
finally:
    for db in reversed(created):
        try: run(f'ALTER DATABASE [{db}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE'); run(f'DROP DATABASE [{db}]')
        except Exception as e: results.setdefault('cleanup_errors',[]).append(str(e))
    c.close()
    (p/'results.json').write_text(json.dumps(results,indent=2,default=str))
    with zipfile.ZipFile('backup_recovery_results.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.write(p/'results.json','results.json'); z.write(__file__,Path(__file__).name)
    print(json.dumps(results,indent=2)); print('Created backup_recovery_results.zip')
