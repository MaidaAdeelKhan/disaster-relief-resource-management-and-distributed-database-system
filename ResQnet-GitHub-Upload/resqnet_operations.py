"""Additional live operations for ResQNet. Local academic demonstration."""
import json
from contextlib import closing
from datetime import datetime, timezone, timedelta
from uuid import uuid4
import pandas as pd
import streamlit as st
from pymongo import MongoClient
from backend import service as db
from config.db_connection import get_connection

def now(): return datetime.now(timezone.utc).replace(tzinfo=None)
def audit(c, table, rid, values, center=None):
    c.execute('INSERT INTO AuditLogs(CenterID,TableName,RecordID,Operation,NewValues,Details) VALUES(?,?,?,?,?,?)',center,table,rid,'INSERT',json.dumps(values,default=str),'ResQNet application')
def transaction(fn):
    with closing(get_connection()) as conn:
        conn.autocommit=False
        try:
            result=fn(conn.cursor()); conn.commit(); return result
        except Exception:
            conn.rollback(); raise

def create_request(center,area,priority,hours,description,items):
    if not items or any(q<=0 for _,q in items) or len({r for r,q in items})!=len(items): raise ValueError('Choose distinct resources with positive quantities.')
    def work(c):
        t=now(); c.execute('INSERT INTO EmergencyRequests(AreaID,CenterID,Priority,RequestDate,ReceivedAt,RequiredBy,Description) OUTPUT INSERTED.RequestID VALUES(?,?,?,?,?,?,?)',area,center,priority,t,t,t+timedelta(hours=hours),description)
        rid=int(c.fetchone()[0]); ids=[]
        for resource,qty in items:
            c.execute('INSERT INTO RequestItems(RequestID,ResourceID,QuantityRequested) OUTPUT INSERTED.RequestItemID VALUES(?,?,?)',rid,resource,qty); ids.append(int(c.fetchone()[0]))
        audit(c,'EmergencyRequests',rid,{'items':items,'priority':priority},center); return {'RequestID':rid,'RequestItemIDs':ids}
    return transaction(work)
def add_stock(center,resource,qty,expiry):
    def work(c):
        c.execute('SELECT StorageCapacity FROM ReliefCenters WITH (UPDLOCK,HOLDLOCK) WHERE CenterID=?',center); capacity=c.fetchone()[0]
        c.execute('SELECT COALESCE(SUM(CAST(QuantityAvailable AS bigint)),0) FROM Inventory WITH (UPDLOCK,HOLDLOCK) WHERE CenterID=?',center)
        if int(c.fetchone()[0])+qty>capacity: raise ValueError('Center capacity exceeded.')
        batch='UI-'+uuid4().hex[:24]; c.execute('INSERT INTO Inventory(CenterID,ResourceID,BatchNumber,QuantityAvailable,ReceivedDate,ExpiryDate) OUTPUT INSERTED.InventoryID VALUES(?,?,?,?,?,?)',center,resource,batch,qty,now().date(),expiry); rid=int(c.fetchone()[0]); audit(c,'Inventory',rid,{'quantity':qty,'batch':batch},center); return {'InventoryID':rid,'BatchNumber':batch}
    return transaction(work)
def register_resource(category,name,unit,perishable,cost):
    def work(c):
        c.execute('INSERT INTO Resources(CategoryID,ResourceName,UnitOfMeasure,IsPerishable,UnitCost) OUTPUT INSERTED.ResourceID VALUES(?,?,?,?,?)',category,name,unit,perishable,cost); rid=int(c.fetchone()[0]); audit(c,'Resources',rid,{'name':name}); return {'ResourceID':rid}
    return transaction(work)
def choose(df,key,label,title,widget):
    return int(st.selectbox(title,df[key].tolist(),format_func=lambda x: str(df.loc[df[key]==x,label].iloc[0]),key=widget))
def submit_result(fn):
    result=fn(); st.session_state['last_write']=result
    if 'RequestID' in result:
        st.session_state['last_request_id']=int(result['RequestID'])
        st.session_state['allocation_exact_id']=int(result['RequestID'])
    st.success('Committed successfully'); st.json(result)
def operations():
    centers=db.query('SELECT CenterID,CenterName FROM ReliefCenters ORDER BY CenterName'); resources=db.query('SELECT ResourceID,ResourceName FROM Resources ORDER BY ResourceName')
    if 'last_write' in st.session_state:
        with st.expander('Last committed record',expanded=True): st.json(st.session_state.last_write)
    t1,t2,t3=st.tabs(['Create request','Receive stock','Register resource'])
    with t1:
        center=choose(centers,'CenterID','CenterName','Receiving center','new_center'); areas=db.query('SELECT AreaID,CONCAT(AreaName,\' / \',District,\' / #\',AreaID) AS Label FROM AffectedAreas ORDER BY AreaName'); area=choose(areas,'AreaID','Label','Affected area','new_area'); selected=st.multiselect('Requested resources',resources.ResourceID.tolist(),format_func=lambda x:resources.loc[resources.ResourceID==x,'ResourceName'].iloc[0]);
        with st.form('new_request'):
            items=[(int(r),int(st.number_input(f"Quantity · {resources.loc[resources.ResourceID==r,'ResourceName'].iloc[0]}",1,100000,1,key=f'qty_{r}'))) for r in selected]; priority=st.slider('Priority (5 = critical)',1,5,3); hours=st.number_input('Required within hours',1,720,24); description=st.text_area('Description',max_chars=500); confirm=st.checkbox('Confirm live database write'); submit=st.form_submit_button('Create emergency request',type='primary')
        if submit and confirm: submit_result(lambda:create_request(center,area,priority,hours,description,items))
        elif submit: st.warning('Confirmation required.')
    with t2:
        with st.form('new_stock'):
            center2=choose(centers,'CenterID','CenterName','Warehouse','stock_center'); resource=choose(resources,'ResourceID','ResourceName','Resource','stock_resource'); qty=st.number_input('Received quantity',1,100000,10); expires=st.checkbox('Has expiry date'); expiry=st.date_input('Expiry date',value=now().date()+timedelta(days=365),min_value=now().date()); confirm=st.checkbox('Confirm live stock receipt'); submit=st.form_submit_button('Receive stock',type='primary')
        if submit and confirm: submit_result(lambda:add_stock(center2,resource,qty,expiry if expires else None))
        elif submit: st.warning('Confirmation required.')
    with t3:
        categories=db.query('SELECT CategoryID,CategoryName FROM ResourceCategories ORDER BY CategoryName')
        with st.form('new_resource'):
            category=choose(categories,'CategoryID','CategoryName','Category','new_cat'); name=st.text_input('Unique resource name',max_chars=150); unit=st.text_input('Unit of measure',value='Unit',max_chars=30); perishable=st.checkbox('Perishable'); cost=st.number_input('Unit cost',min_value=0.0,max_value=9999999999.0,step=1.0); confirm=st.checkbox('Confirm live resource registration'); submit=st.form_submit_button('Register resource',type='primary')
        if submit and confirm:
            if not name.strip() or not unit.strip(): st.error('Name and unit required.')
            else: submit_result(lambda:register_resource(category,name.strip(),unit.strip(),perishable,cost))
        elif submit: st.warning('Confirmation required.')

TABLES={'ReliefCenters':'CenterID','Disasters':'DisasterID','AffectedAreas':'AreaID','ResourceCategories':'CategoryID','Resources':'ResourceID','Inventory':'InventoryID','EmergencyRequests':'RequestID','RequestItems':'RequestItemID','Allocations':'AllocationID','Shipments':'ShipmentID','Reservations':'ReservationID','AuditLogs':'LogID'}
def explorer():
    a,b=st.tabs(['SQL Server','MongoDB'])
    with a:
        table=st.selectbox('SQL table',list(TABLES)); key=TABLES[table]; rid=st.number_input(f'Exact {key} (0 = latest records)',min_value=0,step=1); limit=st.selectbox('Maximum rows',[20,100,500]); st.button('Refresh SQL records'); d=db.query(f'SELECT TOP ({limit}) * FROM dbo.[{table}]'+(f' WHERE [{key}]=?' if rid else '')+f' ORDER BY [{key}] DESC',(int(rid),) if rid else ()); st.dataframe(d,use_container_width=True); st.download_button('Export SQL records',d.to_csv(index=False),f'{table}.csv'); st.code(f'SELECT TOP ({limit}) * FROM dbo.[{table}]'+(f' WHERE [{key}]={int(rid)}' if rid else '')+f' ORDER BY [{key}] DESC;',language='sql')
    with b:
        with MongoClient(db.URI,serverSelectionTimeoutMS=3000) as client:
            names=[n for n in client.list_database_names() if n.startswith('ResQNet')]; name=st.selectbox('MongoDB database',names); collections=client[name].list_collection_names() if name else []; collection=st.selectbox('Collection',collections); st.button('Refresh documents');
            if collection:
                docs=list(client[name][collection].find().sort('_id',-1).limit(20)); st.json(json.loads(json.dumps(docs,default=str)))
