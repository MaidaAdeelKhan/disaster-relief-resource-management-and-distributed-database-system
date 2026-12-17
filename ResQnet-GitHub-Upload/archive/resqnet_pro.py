"""ResQNet command center. Run from the existing project root."""
import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
from html import escape
from datetime import datetime, timezone
import zipfile
from backend import service as db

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
</style>''',unsafe_allow_html=True)
PAGES=['Overview','Inventory','Emergency requests','Allocation & reservations','Shipments','Node health','Experiments']
ICONS=['◈','▣','▤','⇄','▰','◎','◉']
with st.sidebar:
    st.markdown('<div class="brand">ResQ<span>Net</span></div><div class="side-note">RESPONSE COMMAND CENTER</div>',unsafe_allow_html=True)
    st.divider()
    page=st.radio('OPERATIONS',PAGES,format_func=lambda p:f'{ICONS[PAGES.index(p)]}   {p}',label_visibility='visible')
    st.divider()
    st.caption('LOCAL DEPLOYMENT / PAKISTAN')
    st.caption('SQL Server · MongoDB replica set')
    st.caption('Synthetic research dataset')
    st.button('↻ Refresh live data',use_container_width=True)

DESCRIPTIONS=['Live operational intelligence across three relief centers.','Monitor usable stock, shortages and reserved resources.','Prioritize incoming demand and inspect outstanding requirements.','Commit validated allocations and reservations through SQL procedures.','Track dispatches, delivery outcomes and shipment records.','Monitor the three local MongoDB replica-set processes.','Explore recorded database experiments and policy trade-offs.']
st.markdown(f'<div class="hero"><div class="eyebrow">RESQNET / OPERATIONS</div><h1>{escape(page)}</h1><p>{escape(DESCRIPTIONS[PAGES.index(page)])}</p></div>',unsafe_allow_html=True)
st.caption('Local research environment  •  '+datetime.now(timezone.utc).strftime('%d %b %Y · %H:%M UTC'))
COLORS=['#0d9488','#2563eb','#f59e0b','#64748b','#e11d48','#7c3aed']
def chart(fig):
    fig.update_layout(template='plotly_white',paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',font=dict(color='#334155',size=12),margin=dict(l=12,r=12,t=15,b=15),height=310,legend=dict(orientation='h',y=-.18))
    st.plotly_chart(fig,use_container_width=True)
def table(d): st.dataframe(d,use_container_width=True,hide_index=True)
def export(d,name): st.download_button('↓ Export CSV',d.to_csv(index=False).encode('utf-8'),name+'.csv','text/csv',key='export_'+name)
def kpi(col,label,value,hint):
    col.markdown(f'<div class="kpi"><div class="label">{escape(label)}</div><div class="value">{escape(str(value))}</div><div class="hint">{escape(hint)}</div></div>',unsafe_allow_html=True)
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
        for c,(label,key,hint) in zip(st.columns(4),[('Emergency requests','Requests','Total recorded demand'),('Inventory batches','InventoryBatches','Across all relief centers'),('Allocations','Allocations','Recorded resource assignments'),('Shipments','Shipments','Recorded logistics movements')]): kpi(c,label,f'{int(s[key]):,}',hint)
        st.write('')
        a,b=st.columns([1.1,1])
        with a:
            with st.container(border=True):
                st.subheader('Demand by relief center'); d=db.center_summary(); d['CenterName']=d.CenterName.str.replace(' Relief Center','',regex=False)
                fig=px.bar(d,x='Requests',y='CenterName',orientation='h',color='CenterName',color_discrete_sequence=COLORS,text_auto=True); fig.update_layout(showlegend=False); chart(fig)
        with b:
            with st.container(border=True):
                st.subheader('Request lifecycle'); d=db.query('SELECT Status, COUNT_BIG(*) AS Total FROM EmergencyRequests GROUP BY Status'); chart(px.pie(d,names='Status',values='Total',hole=.68,color_discrete_sequence=COLORS))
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
            d=db.query("SELECT TOP (200) RequestID,Priority,Status FROM EmergencyRequests WHERE Status IN ('Pending','PartiallyAllocated') AND ReceivedAt<=SYSUTCDATETIME() ORDER BY Priority DESC,RequestID DESC")
            if d.empty: st.info('No eligible requests.')
            else:
                rid=select(d,'RequestID','Request ID','allocate_request'); items=db.request_items(rid); items=items[items.Remaining>0]; table(items)
                if not items.empty:
                    item=select(items,'RequestItemID','Request item','allocate_item'); batches=db.eligible_batches(item); table(batches)
                    if not batches.empty:
                        batch=select(batches,'InventoryID','Inventory batch','allocate_batch'); limit=min(int(items.loc[items.RequestItemID==item,'Remaining'].iloc[0]),int(batches.loc[batches.InventoryID==batch,'FreeStock'].iloc[0]))
                        with st.form(f'allocate_{item}_{batch}'):
                            qty=st.number_input('Quantity',1,limit,1); confirm=st.checkbox('Confirm live allocation'); submit=st.form_submit_button('Commit allocation',type='primary')
                        if submit:
                            if confirm:
                                result=db.allocate(item,batch,qty); st.success('Allocation procedure completed'); st.json(result)
                            else: st.info('Confirmation required.')
                    else: st.info('No eligible stock batches.')
                else: st.info('No outstanding items.')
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
