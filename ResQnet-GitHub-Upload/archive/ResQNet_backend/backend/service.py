"""ResQNet database service. Run from the project root."""
from contextlib import closing
import pandas as pd
from pymongo import MongoClient
from config.db_connection import get_connection

URI = 'mongodb://localhost:27018,localhost:27019,localhost:27020/?replicaSet=ResQNetRS'

def query(sql, params=()):
    with closing(get_connection()) as conn:
        cur = conn.cursor()
        cur.execute(sql, *params)
        return pd.DataFrame.from_records([tuple(r) for r in cur.fetchall()], columns=[c[0] for c in cur.description])

def overview():
    return query('''SELECT (SELECT COUNT_BIG(*) FROM EmergencyRequests) AS Requests,
    (SELECT COUNT_BIG(*) FROM Inventory) AS InventoryBatches,
    (SELECT COUNT_BIG(*) FROM Allocations) AS Allocations,
    (SELECT COUNT_BIG(*) FROM Shipments) AS Shipments''')

def center_summary():
    return query('''SELECT c.CenterName, COUNT_BIG(e.RequestID) AS Requests
    FROM ReliefCenters c LEFT JOIN EmergencyRequests e ON c.CenterID=e.CenterID GROUP BY c.CenterName''')

def inventory():
    return query('SELECT * FROM dbo.vw_InventoryAvailability ORDER BY CenterName, ResourceName')

def requests(priority=4):
    return query('''SELECT TOP (200) e.RequestID,c.CenterName,e.Priority,e.Status,e.RequiredBy
    FROM EmergencyRequests e JOIN ReliefCenters c ON c.CenterID=e.CenterID
    WHERE e.Priority>=? ORDER BY e.Priority DESC,e.RequestID DESC''',(int(priority),))

def request_items(request_id):
    return query('''SELECT ri.RequestItemID,r.ResourceName,ri.QuantityRequested,
    ri.QuantityRequested-COALESCE(a.Allocated,0) AS Remaining
    FROM RequestItems ri JOIN Resources r ON r.ResourceID=ri.ResourceID
    OUTER APPLY (SELECT SUM(QuantityAllocated) AS Allocated FROM Allocations
    WHERE RequestItemID=ri.RequestItemID AND Status IN ('Confirmed','Dispatched','Delivered')) a
    WHERE ri.RequestID=?''',(int(request_id),))

def eligible_batches(item_id):
    return query('''SELECT i.InventoryID,c.CenterName,i.BatchNumber,i.QuantityAvailable-i.QuantityReserved AS FreeStock,i.ExpiryDate
    FROM Inventory i JOIN ReliefCenters c ON c.CenterID=i.CenterID JOIN RequestItems ri ON ri.ResourceID=i.ResourceID
    WHERE ri.RequestItemID=? AND i.QuantityAvailable>i.QuantityReserved AND i.ReceivedDate<=CAST(SYSUTCDATETIME() AS date)
    AND (i.ExpiryDate IS NULL OR i.ExpiryDate>=CAST(SYSUTCDATETIME() AS date))
    ORDER BY CASE WHEN i.ExpiryDate IS NULL THEN 1 ELSE 0 END,i.ExpiryDate,i.InventoryID''',(int(item_id),))

def procedure(sql, params):
    with closing(get_connection()) as conn:
        conn.autocommit=True  # procedures own their transaction
        cur=conn.cursor(); cur.execute(sql,*params)
        while cur.description is None:
            if not cur.nextset(): raise RuntimeError('Procedure returned no result')
        return dict(zip([c[0] for c in cur.description],tuple(cur.fetchone())))

def allocate(item_id, inventory_id, quantity):
    return procedure('EXEC dbo.usp_AllocateResource @RequestItemID=?, @InventoryID=?, @Quantity=?',tuple(map(int,(item_id,inventory_id,quantity))))

def reserve(inventory_id, center_id, quantity, hours=24):
    return procedure('EXEC dbo.usp_CreateReservation @InventoryID=?, @CenterID=?, @Quantity=?, @DurationHours=?',tuple(map(int,(inventory_id,center_id,quantity,hours))))

def shipments():
    return query('SELECT TOP (200) ShipmentID,AllocationID,TrackingNumber,QuantityShipped,DispatchDate,ExpectedDelivery,ActualDelivery,Status FROM Shipments ORDER BY ShipmentID DESC')

def node_health():
    rows=[]
    for name,port in [('Lahore',27018),('Multan',27019),('Rawalpindi',27020)]:
        try:
            with MongoClient(f'mongodb://localhost:{port}/?directConnection=true',serverSelectionTimeoutMS=2000,connectTimeoutMS=2000,socketTimeoutMS=3000) as client:
                h=client.admin.command('hello')
                rows.append({'Center':name,'Port':port,'Role':'PRIMARY' if h.get('isWritablePrimary') else 'SECONDARY' if h.get('secondary') else 'OTHER','ReplicaSet':h.get('setName'),'Error':''})
        except Exception as exc:
            rows.append({'Center':name,'Port':port,'Role':'UNREACHABLE','ReplicaSet':None,'Error':str(exc)})
    return pd.DataFrame(rows)
