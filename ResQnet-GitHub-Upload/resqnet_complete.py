"""ResQNet command center. Run from the existing project root."""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
from html import escape
from datetime import datetime, timezone
import zipfile
from backend import service as db
import resqnet_operations as ops

st.set_page_config(page_title='ResQNet | Command Center',page_icon='🛡️',layout='wide')
st.markdown('''<style>
.stApp {background:#f1f5f9;color:#14263c;}
[data-testid="stHeader"] {background:transparent;}
.block-container {padding-top:2.3rem;padding-bottom:2rem;max-width:1500px;}
[data-testid="stSidebar"] {background:#101e32;min-width:240px;}
[data-testid="stSidebar"] * {color:#e5edf7 !important;}
[data-testid="stSidebar"] [role="radiogroup"] {gap:5px;}
[data-testid="stSidebar"] [role="radiogroup"] label {padding:10px 12px;border-radius:8px;}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {background:#1d4051;}
[data-testid="stSidebar"] button {background:#24384e;border:1px solid #40546b;}
[data-testid="stVerticalBlockBorderWrapper"] {background:white;border-radius:14px;border-color:#dce5ee;}
[data-testid="stMetric"] {background:white;border:1px solid #dce5ee;border-radius:12px;padding:17px;}
[data-testid="stMetricValue"] {color:#102c46;font-weight:700;}
.stButton button,.stDownloadButton button {border-radius:8px;}
.stButton button[kind="primary"], [data-testid="stFormSubmitButton"] button[kind="primary"] {background:#087f82;border-color:#087f82;color:white;}
.hero {background:linear-gradient(110deg,#10243d,#15545c);border-radius:16px;padding:24px 30px;color:white;margin-bottom:16px;}
.hero h1 {color:white;font-size:32px;margin:5px 0 7px;padding:0;}.hero p {color:#c7e2e7;margin:0;}.eyebrow {font-size:11px;font-weight:700;letter-spacing:2px;color:#81e1d5;}
.kpi {background:white;border:1px solid #dce5ee;border-radius:13px;padding:18px;min-height:125px;border-top:3px solid #0d9488;}.kpi .label {font-size:13px;color:#53677c;}.kpi .value {font-size:30px;font-weight:750;color:#102c46;line-height:1.5;}.kpi .hint {font-size:11px;color:#65788c;}
.brand {font-size:29px;font-weight:800;letter-spacing:-1px;}.brand span {color:#5eead4!important;}.side-note {font-size:11px;letter-spacing:1.5px;color:#9db2c9!important;}
.node {background:white;border:1px solid #dce5ee;border-radius:12px;padding:17px;}.node h3 {margin:0;font-size:19px;}.node p {margin:6px 0;color:#53677c;}

[data-testid="stSidebar"] {background:linear-gradient(155deg,#102032,#0d1929);}
[data-testid="stSidebar"] [data-testid="stButton"] button {justify-content:flex-start;text-align:left;border:0;background:transparent;min-height:43px;font-weight:500;}
[data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"] {background:#16414c;border-left:4px solid #2dd4bf;}
[data-testid="stSidebar"] [data-testid="stButton"] button:hover {background:#23394b;}
[data-testid="stHeader"] {background:#f1f5f9;}
.block-container {padding-top:3.3rem;max-width:1600px;}
.hero {position:relative;overflow:hidden;box-shadow:0 6px 18px #10243d18;background:repeating-linear-gradient(135deg,transparent 0 42px,#ffffff06 43px 44px),linear-gradient(110deg,#10243d,#15545c);}
.kpi {box-shadow:0 3px 9px #14263c0d;min-height:145px;position:relative;}
.kpi .label {font-weight:650;color:#24364a;}.kpi .value {font-size:29px;}.kpi .hint {font-size:12px;}
.kpi-icon {float:right;width:34px;height:34px;border-radius:10px;display:grid;place-items:center;}
[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stVerticalBlock"]:has(> [data-testid="stHeading"]) {border-radius:14px;}
[data-testid="stVerticalBlockBorderWrapper"] {box-shadow:0 3px 12px #14263c0b;}
</style>''',unsafe_allow_html=True)
PAGES=['Overview','Inventory','Emergency requests','Allocation & reservations','Shipments','Node health','Experiments','Manage records','Database Explorer']
ICONS=['⌂','▣','△','⇄','▱','◎','⚗','＋','▤']
if 'resq_page' not in st.session_state: st.session_state.resq_page='Overview'
with st.sidebar:
    st.markdown('<div style="width:44px;height:44px;background:#16414c;border-radius:12px;display:grid;place-items:center;margin-bottom:14px"><svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#5eead4" stroke-width="1.7"><path d="M2 12h5l3-8 4 16 3-8h5"/></svg></div><div class="brand">ResQ<span>Net</span></div><div class="side-note">RESPONSE COMMAND CENTER</div>',unsafe_allow_html=True)
    st.divider(); st.caption('OPERATIONS')
    for i,p in enumerate(PAGES):
        if st.button(f'{ICONS[i]}   {p}',key='nav_'+str(i),type='primary' if st.session_state.resq_page==p else 'secondary',use_container_width=True):
            st.session_state.resq_page=p; st.rerun()
    st.divider(); st.caption('OPERATIONS OFFICER · LOCAL DEMO')
    st.caption('SQL Server · MongoDB replica set'); st.caption('Synthetic research dataset')
    st.button('↻ Refresh live data',use_container_width=True)
page=st.session_state.resq_page

DESCRIPTIONS=['Live operational intelligence across three relief centers.','Monitor usable stock, shortages and reserved resources.','Prioritize incoming demand and inspect outstanding requirements.','Commit validated allocations and reservations through SQL procedures.','Track dispatches, delivery outcomes and shipment records.','Monitor the three local MongoDB replica-set processes.','Explore recorded database experiments and policy trade-offs.','Create emergency requests, receive stock and register resources.','Inspect live SQL records and MongoDB documents.']
st.markdown(f'<div class="hero"><div class="eyebrow">RESQNET / OPERATIONS</div><h1>{escape(page)}</h1><p>{escape(DESCRIPTIONS[PAGES.index(page)])}</p></div>',unsafe_allow_html=True)
st.caption('Local research environment  •  '+datetime.now(timezone.utc).strftime('%d %b %Y · %H:%M UTC'))
COLORS=['#0d9488','#2563eb','#f59e0b','#64748b','#e11d48','#7c3aed']
def chart(fig):
    fig.update_layout(template='plotly_white',paper_bgcolor='#ffffff',plot_bgcolor='#ffffff',font=dict(color='#334155',size=12),margin=dict(l=12,r=12,t=15,b=15),height=300,legend=dict(orientation='h',y=-.12,x=.5,xanchor='center',font=dict(size=11)))
    st.plotly_chart(fig,use_container_width=True)
def table(d): st.dataframe(d,use_container_width=True,hide_index=True)
def export(d,name): st.download_button('↓ Export CSV',d.to_csv(index=False).encode('utf-8'),name+'.csv','text/csv',key='export_'+name)
def kpi(col,label,value,hint,accent='#0d9488',symbol='▣',detail=''):
    col.markdown(f'<div class="kpi" style="border-top-color:{accent}"><div class="kpi-icon" style="background:{accent}18;color:{accent};font-size:22px">{symbol}</div><div class="label">{escape(label)}</div><div class="value">{escape(str(value))}</div><div class="hint">{escape(hint)}</div><div style="color:{accent};font-size:12px;font-weight:600;margin-top:10px">{escape(detail)}</div></div>',unsafe_allow_html=True)

def select(d,col,label,key): return st.selectbox(label,d[col].dropna().unique().tolist(),key=key)
def nodes(d):
    for c,(_,r) in zip(st.columns(3),d.iterrows()):
        color='#059669' if r.Role in ('PRIMARY','SECONDARY') else '#dc2626'
        c.markdown(f'<div class="node"><h3>{escape(str(r.Center))}</h3><p>Port {int(r.Port)} · MongoDB</p><strong style="color:{color}">● {escape(str(r.Role))}</strong></div>',unsafe_allow_html=True)
def status_chart(d):
    chart(px.bar(d,x='Status',y='Total',color='Status',color_discrete_sequence=COLORS,text_auto=True))
try:
    if page=='Overview':
        s=db.overview().iloc[0]
        d=db.center_summary(); d['CenterName']=d.CenterName.str.replace(' Relief Center','',regex=False)
        lifecycle=db.query('SELECT Status, COUNT_BIG(*) AS Total FROM EmergencyRequests GROUP BY Status')
        extras=db.query("SELECT (SELECT COUNT_BIG(*) FROM EmergencyRequests WHERE Priority=5) AS Critical, (SELECT COUNT_BIG(*) FROM Shipments WHERE Status='InTransit') AS Transit, (SELECT COUNT_BIG(*) FROM Inventory WHERE QuantityAvailable>QuantityReserved) AS FreeBatches, (SELECT COUNT_BIG(*) FROM Allocations WHERE Status='Delivered') AS Delivered").iloc[0]
        a,b=st.columns([3,1]); a.caption('LIVE DATABASE SNAPSHOT · Refresh to update'); b.download_button('Export overview',pd.DataFrame([s.to_dict()|extras.to_dict()]).to_csv(index=False),'overview.csv','text/csv',use_container_width=True)
        for c,(label,key,hint,accent,symbol,detail) in zip(st.columns(4),[('Emergency requests','Requests','Total recorded demand','#0d9488','△',f"{int(extras.Critical):,} critical priority"),('Inventory batches','InventoryBatches','Across all relief centers','#0891b2','▣',f"{int(extras.FreeBatches):,} with free stock"),('Allocations','Allocations','Recorded resource assignments','#2563eb','⇄',f"{int(extras.Delivered):,} delivered"),('Shipments','Shipments','Recorded logistics movements','#7c3aed','▱',f"{int(extras.Transit):,} in transit")]): kpi(c,label,f'{int(s[key]):,}',hint,accent,symbol,detail)
        st.write('')
        a,b=st.columns([1.1,1])
        with a:
            with st.container(border=True):
                st.subheader('Demand by relief center')
                d=d.sort_values('Requests',ascending=True)
                fig=go.Figure(go.Bar(x=d.Requests,y=d.CenterName,orientation='h',marker=dict(color=[{'Lahore':'#2563eb','Multan':'#0d9488','Rawalpindi':'#f59e0b'}.get(x,'#64748b') for x in d.CenterName]),text=[f'{x:,}' for x in d.Requests],textposition='inside',insidetextanchor='end',textfont=dict(color='white',size=13),hovertemplate='%{y}: %{x:,} requests<extra></extra>'))
                fig.update_layout(showlegend=False,bargap=.30,xaxis=dict(title=None,gridcolor='#e7edf3',zeroline=False),yaxis=dict(title=None,showgrid=False))
                if 'barcornerradius' in go.Layout()._valid_props: fig.update_layout(barcornerradius=7)
                chart(fig)
        with b:
            with st.container(border=True):
                st.subheader('Request lifecycle')
                palette={'PartiallyAllocated':'#0d9488','Pending':'#2563eb','Allocated':'#f59e0b','Dispatched':'#7c3aed','Completed':'#22c55e','Cancelled':'#e11d48'}
                fig=go.Figure(go.Pie(labels=lifecycle.Status,values=lifecycle.Total,hole=.72,sort=False,marker=dict(colors=[palette.get(x,'#64748b') for x in lifecycle.Status],line=dict(color='#ffffff',width=3)),textinfo='none',hovertemplate='%{label}: %{value:,} (%{percent})<extra></extra>'))
                fig.add_annotation(text=f'<b>{int(s.Requests):,}</b><br><span style="font-size:12px">Requests</span>',x=.5,y=.5,showarrow=False,font=dict(size=20,color='#10243d'))
                chart(fig)
        st.subheader('Distributed infrastructure'); nodes(db.node_health())
        with st.container(border=True):
            st.subheader('Critical outstanding requests'); table(db.query("SELECT TOP (10) e.RequestID,c.CenterName,e.Priority,e.Status,e.RequiredBy FROM EmergencyRequests e JOIN ReliefCenters c ON c.CenterID=e.CenterID WHERE e.Priority=5 AND e.Status IN ('Pending','PartiallyAllocated') ORDER BY e.RequiredBy,e.RequestID"))
    elif page=='Inventory':
        d=db.inventory(); a,b,c=st.columns(3); center=a.selectbox('Relief center',['All']+sorted(d.CenterName.unique().tolist())); cat=b.selectbox('Category',['All']+sorted(d.CategoryName.unique().tolist())); status=c.selectbox('Stock status',['All']+sorted(d.StockStatus.unique().tolist())); term=st.text_input('Search resource name')
        for col,val in [('CenterName',center),('CategoryName',cat),('StockStatus',status)]:
            if val!='All': d=d[d[col]==val]
        d=d[d.ResourceName.str.contains(term,case=False,regex=False,na=False)]
        for c,(label,value) in zip(st.columns(3),[('Resource summaries',len(d)),('Out of stock',int((d.StockStatus=='Out of Stock').sum())),('Centers represented',d.CenterName.nunique())]): kpi(c,label,f'{value:,}','Current filter')
        st.write(''); table(d); export(d,'inventory')
    elif page=='Emergency requests':
        a,b,c=st.columns(3); priority=a.slider('Minimum priority',1,5,4); centers=db.query('SELECT CenterID,CenterName FROM ReliefCenters ORDER BY CenterName'); center=b.selectbox('Relief center',['All']+centers.CenterName.tolist()); status=c.selectbox('Status',['All','Pending','PartiallyAllocated','Allocated','Dispatched','Completed','Cancelled']); rid=st.number_input('Exact request ID (0 = all)',min_value=0,step=1)
        sql='SELECT TOP (200) e.RequestID,c.CenterName,e.Priority,e.Status,e.RequiredBy FROM EmergencyRequests e JOIN ReliefCenters c ON c.CenterID=e.CenterID WHERE 1=1'; params=[]
        if rid: sql+=' AND e.RequestID=?'; params.append(int(rid))
        else:
            sql+=' AND e.Priority>=?'; params.append(priority)
            if center!='All': sql+=' AND c.CenterName=?'; params.append(center)
            if status!='All': sql+=' AND e.Status=?'; params.append(status)
        d=db.query(sql+' ORDER BY e.Priority DESC,e.RequestID DESC',tuple(params)); st.caption('Up to 200 matching records. Exact ID overrides other filters.'); table(d); export(d,'requests')
        if not d.empty:
            with st.container(border=True):
                st.subheader('Request details'); table(db.request_items(select(d,'RequestID','Inspect request','inspect')))
    elif page=='Allocation & reservations':
        st.warning('Live SQL writes. Confirm only deliberate changes to the synthetic dataset. Offline quota consumption is not implemented.')
        t1,t2=st.tabs(['Allocate resources','Create reservation'])
        with t1:
            if 'allocation_receipt' in st.session_state:
                st.success('Last allocation committed successfully.')
                st.json(st.session_state.allocation_receipt)
            recent=db.query("SELECT TOP (200) RequestID,Priority,Status FROM EmergencyRequests WHERE Status IN ('Pending','PartiallyAllocated') AND ReceivedAt<=SYSUTCDATETIME() ORDER BY RequestID DESC")
            mode=st.radio('Find request',['Exact Request ID','Recent outstanding requests'],horizontal=True,key='allocation_search_mode')
            if mode=='Exact Request ID':
                default=int(st.session_state.get('last_request_id',int(recent.RequestID.iloc[0]) if not recent.empty else 1))
                rid=int(st.number_input('Request ID',min_value=1,max_value=2147483647,value=default,step=1,key='allocation_exact_id'))
            else:
                rid=int(select(recent,'RequestID','Recent request','allocation_recent_id')) if not recent.empty else None
            st.button('Refresh request and inventory',key='allocation_refresh')
            if rid is None:
                st.info('No outstanding requests.')
            else:
                request=db.query("SELECT RequestID,Priority,Status,ReceivedAt,CASE WHEN ReceivedAt<=SYSUTCDATETIME() THEN 1 ELSE 0 END AS IsReceived FROM EmergencyRequests WHERE RequestID=?",(rid,))
                if request.empty:
                    st.warning(f'Request {rid} does not exist.')
                else:
                    table(request.drop(columns=['IsReceived']))
                    if request.Status.iloc[0] not in ('Pending','PartiallyAllocated') or not int(request.IsReceived.iloc[0]):
                        st.info('This request is not eligible for allocation.')
                    else:
                        items=db.request_items(rid); items=items[items.Remaining>0]; table(items)
                        if items.empty:
                            st.info('No outstanding items.')
                        else:
                            item=int(st.selectbox('Request item',items.RequestItemID.tolist(),format_func=lambda x: f"{x} — {items.loc[items.RequestItemID==x,'ResourceName'].iloc[0]}",key=f'allocate_item_{rid}'))
                            batches=db.eligible_batches(item); table(batches)
                            if batches.empty:
                                st.info('No eligible stock batches for this resource.')
                            else:
                                batch=int(st.selectbox('Inventory batch',batches.InventoryID.tolist(),format_func=lambda x: f"{x} — {batches.loc[batches.InventoryID==x,'CenterName'].iloc[0]} — free: {batches.loc[batches.InventoryID==x,'FreeStock'].iloc[0]}",key=f'allocate_batch_{rid}_{item}'))
                                limit=min(int(items.loc[items.RequestItemID==item,'Remaining'].iloc[0]),int(batches.loc[batches.InventoryID==batch,'FreeStock'].iloc[0]))
                                with st.form(f'allocate_{rid}_{item}_{batch}_{limit}',clear_on_submit=True):
                                    qty=st.number_input('Quantity',min_value=1,max_value=limit,value=limit,step=1)
                                    confirm=st.checkbox('Confirm live allocation')
                                    submit=st.form_submit_button('Commit allocation',type='primary')
                                if submit:
                                    if confirm:
                                        result=db.allocate(item,batch,qty)
                                        st.session_state.allocation_receipt=result
                                        st.rerun()
                                    else:
                                        st.info('Confirmation required.')
        with t2:
            centers=db.query('SELECT CenterID,CenterName FROM ReliefCenters ORDER BY CenterID'); center=st.selectbox('Authorized center',centers.CenterID.tolist(),format_func=lambda x: centers.loc[centers.CenterID==x,'CenterName'].iloc[0]); batch=st.number_input('Inventory ID',min_value=1,step=1,key='reserve_batch'); info=db.query('SELECT InventoryID,QuantityAvailable-QuantityReserved AS FreeStock,ExpiryDate FROM Inventory WHERE InventoryID=?',(int(batch),)); table(info)
            if not info.empty and int(info.FreeStock.iloc[0])>0:
                with st.form(f'reserve_{batch}_{center}'):
                    qty=st.number_input('Reserve quantity',1,int(info.FreeStock.iloc[0]),1); hours=st.number_input('Duration (hours)',1,168,24); confirm=st.checkbox('Confirm live reservation'); submit=st.form_submit_button('Commit reservation',type='primary')
                if submit and confirm: result=db.reserve(batch,center,qty,hours); st.success('Reservation procedure completed'); st.json(result)
                elif submit: st.info('Confirmation required.')
            else: st.info('No free stock in this batch.')
    elif page=='Shipments':
        with st.container(border=True): status_chart(db.query('SELECT Status,COUNT_BIG(*) AS Total FROM Shipments GROUP BY Status'))
        status=st.selectbox('Shipment status',['All','Scheduled','InTransit','Delivered','Delayed','Cancelled']); term=st.text_input('Tracking number contains'); sql='SELECT TOP (200) ShipmentID,AllocationID,TrackingNumber,QuantityShipped,DispatchDate,ExpectedDelivery,ActualDelivery,Status FROM Shipments WHERE 1=1'; params=[]
        if status!='All': sql+=' AND Status=?'; params.append(status)
        if term: sql+=' AND CHARINDEX(?,TrackingNumber)>0'; params.append(term)
        d=db.query(sql+' ORDER BY ShipmentID DESC',tuple(params)); st.caption('Latest 200 matching shipments'); table(d); export(d,'shipments')
    elif page=='Node health':
        st.button('Refresh node health'); d=db.node_health(); nodes(d); st.write(''); table(d); st.caption('City labels represent logical sites on one laptop, not geographically separated servers.')
    elif page=='Manage records':
        ops.operations()
    elif page=='Database Explorer':
        ops.explorer()
    else:
        st.caption('Recorded experimental evidence; not live benchmarks.'); p=Path('allocation_conflict_results.zip')
        if p.exists():
            with zipfile.ZipFile(p) as z: d=pd.read_csv(z.open('comparison.csv'))
            with st.container(border=True):
                st.subheader('Offline allocation policy simulation'); chart(px.bar(d,x='policy',y=['offline_accepted','offline_overcommit','final_overcommit'],barmode='group',color_discrete_sequence=COLORS)); table(d)
        else: st.info('Place allocation_conflict_results.zip in the project root.')
        st.subheader('Evidence archive'); files=sorted(Path('.').glob('*results*.zip'))
        if files:
            p=st.selectbox('Experiment archive',files,format_func=lambda p:p.name); st.download_button('Download selected evidence',p.read_bytes(),p.name,'application/zip')
            with zipfile.ZipFile(p) as z:
                csvs=[n for n in z.namelist() if n.endswith('.csv')]
                if csvs: n=st.selectbox('Preview result table',csvs); table(pd.read_csv(z.open(n)).head(500))
        else: st.info('No experiment archives found.')
except Exception as exc:
    st.error(f'Operation failed: {exc}'); st.info('Check database connectivity and inputs. For write failures, verify database state before retrying.')
