import csv, zipfile
from pathlib import Path
p=Path('evidence/timestamp_protocols'); p.mkdir(parents=True,exist_ok=True)
# T1 older than T2. Each scenario starts with one granted lock.
rows=[]
for protocol in ('Wait-die','Wound-wait'):
    for requester,holder in ((1,2),(2,1)):
        older=requester<holder
        if protocol=='Wait-die':
            action='WAIT' if older else 'ABORT REQUESTER'
        else:
            action='ABORT HOLDER AND GRANT' if older else 'WAIT'
        victim=requester if action=='ABORT REQUESTER' else holder if action=='ABORT HOLDER AND GRANT' else None
        rows.append([protocol,requester,holder,action,victim, victim if victim else '', 'Simulation'])
with (p/'decisions.csv').open('w',newline='') as f:
    w=csv.writer(f); w.writerow(['Protocol','Requester timestamp','Holder timestamp','Decision','Rollback timestamp','Restart timestamp','Method']); w.writerows(rows)
# Two-lock conflict: T1 holds A, T2 holds B, T1 requests B first.
traces=[['Wait-die',1,'T1 locks A'],['Wait-die',2,'T2 locks B'],['Wait-die',3,'T1 requests B and waits'],['Wait-die',4,'T2 requests A and aborts; releases B'],['Wait-die',5,'T1 obtains B and commits'],['Wait-die',6,'T2 restarts with timestamp 2 and commits'],['Wound-wait',1,'T1 locks A'],['Wound-wait',2,'T2 locks B'],['Wound-wait',3,'T1 requests B; wounds T2 and obtains B'],['Wound-wait',4,'T1 commits'],['Wound-wait',5,'T2 restarts with timestamp 2 and commits']]
with (p/'illustrative_trace.csv').open('w',newline='') as f:
    w=csv.writer(f); w.writerow(['Protocol','Step','Illustrative event']); w.writerows(traces)
with zipfile.ZipFile('timestamp_protocols_results.zip','w',zipfile.ZIP_DEFLATED) as z:
    for f in p.glob('*.csv'): z.write(f,f.name)
    z.write(__file__,Path(__file__).name)
for row in rows: print(row)
print('Created timestamp_protocols_results.zip')
