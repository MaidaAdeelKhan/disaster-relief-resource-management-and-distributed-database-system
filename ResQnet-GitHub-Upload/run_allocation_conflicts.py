import json, csv, zipfile
from pathlib import Path

# Deterministic policy simulation: one shared pool, two disconnected clients.
stock=10
requests={'Lahore':7,'Multan':6}
quotas={'Lahore':6,'Multan':4}
rows=[]
for policy in ['Centralized','Uncoordinated','ReservationBased','EventualReconciliation']:
    remaining=stock; accepted={}; final={}; events=[]
    for site, demand in requests.items():
        if policy=='Centralized': grant=0  # both clients disconnected
        elif policy=='ReservationBased': grant=min(demand,quotas[site])
        else: grant=min(demand,stock)  # stale local snapshot
        accepted[site]=grant
        events.append({'site':site,'requested':demand,'offline_accepted':grant})
    for site,demand in requests.items():
        if policy=='Centralized': grant=min(demand,remaining)
        elif policy=='EventualReconciliation': grant=min(accepted[site],remaining)
        else: grant=accepted[site]
        final[site]=grant; remaining-=grant
    row={'policy':policy,'offline_accepted':sum(accepted.values()),'offline_overcommit':max(0,sum(accepted.values())-stock),'final_allocated':sum(final.values()),'final_overcommit':max(0,-remaining),'remaining':remaining,'unfulfilled':sum(requests.values())-sum(final.values()),'revoked':sum(max(0,accepted[s]-final[s]) for s in requests)}
    rows.append(row)
    events.append({'final_by_site':final,'remaining':remaining})
    print(row)
    if policy=='Centralized': assert sum(accepted.values())==0 and remaining==0
    if policy=='Uncoordinated': assert remaining==-3
    if policy=='ReservationBased': assert remaining==0 and all(accepted[s]<=quotas[s] for s in requests)
    if policy=='EventualReconciliation': assert remaining==0 and row['revoked']==3
    row['events']=events
out=Path('evidence/allocation_conflicts'); out.mkdir(parents=True,exist_ok=True)
(out/'results.json').write_text(json.dumps({'type':'deterministic policy simulation, not live distributed writes','stock':stock,'requests':requests,'quotas':quotas,'reconciliation_order':list(requests),'results':rows},indent=2))
with (out/'comparison.csv').open('w',newline='') as f:
    fields=[k for k in rows[0] if k!='events']; w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(rows)
with zipfile.ZipFile('allocation_conflict_results.zip','w',zipfile.ZIP_DEFLATED) as z:
    for name in ['results.json','comparison.csv']: z.write(out/name,name)
    z.write(__file__,Path(__file__).name)
print('Created allocation_conflict_results.zip')
