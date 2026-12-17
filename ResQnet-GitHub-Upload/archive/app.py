"""ResQNet local demonstration dashboard. Run from project root."""
import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
import zipfile
from backend import service as db

st.set_page_config(page_title='ResQNet | Disaster Response',page_icon='🚑',layout='wide')
st.sidebar.title('ResQNet')
st.sidebar.caption('Disaster response • Database laboratory')
page=st.sidebar.radio('Navigation',['Overview','Inventory','Emergency requests','Allocation & reservations','Shipments','Node health','Experiments'])
st.sidebar.caption('Local demonstration • Synthetic data')
st.title(page)

def table(df):
    st.dataframe(df, use_container_width=True, hide_index=True)

def choose(df,col,label):
    return st.selectbox(label, sorted(df[col].dropna().unique().tolist()))

def download(df,name):
    st.download_button('Export CSV',df.to_csv(index=False).encode('utf-8'),name+'.csv','text/csv')

try:
    if page=='Overview':
        st.caption('Live SQL Server statistics')
        stats=db.overview().iloc[0]
        for c,(label,key) in zip(st.columns(4), [('Emergency requests','Requests'),('Inventory batches','InventoryBatches'),('Allocations','Allocations'),('Shipments','Shipments')]):
            c.metric(label,f'{int(stats[key]):,}')
        a,b=st.columns(2)
        with a:
            st.subheader('Requests by relief center')
            st.plotly_chart(px.bar(db.center_summary(),x='CenterName',y='Requests',color='CenterName',text_auto=True),use_container_width=True)
        with b:
            st.subheader('Request status distribution')
            d=db.query('SELECT Status, COUNT_BIG(*) AS Total FROM EmergencyRequests GROUP BY Status')
            st.plotly_chart(px.pie(d,names='Status',values='Total',hole=.5),use_container_width=True)
        st.subheader('Replica set health'); table(db.node_health())
    elif page=='Inventory':
        d=db.inventory(); a,b=st.columns(2)
        center=a.selectbox('Center',['All']+sorted(d.CenterName.unique().tolist()))
        category=b.selectbox('Category',['All']+sorted(d.CategoryName.unique().tolist()))
        if center!='All': d=d[d.CenterName==center]
        if category!='All': d=d[d.CategoryName==category]
        term=st.text_input('Search resource')
        d=d[d.ResourceName.str.contains(term,case=False,regex=False,na=False)]
        st.metric('Matching resource summaries',len(d)); table(d); download(d,'inventory')
    elif page=='Emergency requests':
        priority=st.slider('Minimum priority',1,5,4)
        d=db.requests(priority); st.caption('Up to 200 requests, highest priority first.')
        table(d); download(d,'requests')
        if not d.empty:
            rid=choose(d,'RequestID','Inspect request'); table(db.request_items(rid))
    elif page=='Allocation & reservations':
        st.warning('These forms commit real changes to your synthetic SQL dataset. Use only for deliberate demonstration. Offline quota consumption is not implemented.')
        tab1,tab2=st.tabs(['Allocate stock','Reserve stock'])
        with tab1:
            d=db.query("SELECT TOP (200) RequestID, Priority, Status FROM EmergencyRequests WHERE Status IN ('Pending','PartiallyAllocated') AND ReceivedAt<=SYSUTCDATETIME() ORDER BY Priority DESC,RequestID DESC")
            if d.empty: st.info('No eligible requests.')
            else:
                rid=choose(d,'RequestID','Request'); items=db.request_items(rid); items=items[items.Remaining>0]; table(items)
                if not items.empty:
                    item=choose(items,'RequestItemID','Request item'); batches=db.eligible_batches(item); table(batches)
                    if not batches.empty:
                        batch=choose(batches,'InventoryID','Inventory batch'); limit=min(int(items.loc[items.RequestItemID==item,'Remaining'].iloc[0]),int(batches.loc[batches.InventoryID==batch,'FreeStock'].iloc[0]))
                        with st.form('allocate'):
                            qty=st.number_input('Quantity',1,limit,1); confirm=st.checkbox('Confirm allocation'); submit=st.form_submit_button('Commit allocation')
                        if submit and confirm: st.success(str(db.allocate(item,batch,qty)))
                        elif submit: st.info('Confirmation required.')
        with tab2:
            centers=db.query('SELECT CenterID,CenterName FROM ReliefCenters ORDER BY CenterID')
            center=st.selectbox('Authorized relief center',centers.CenterID.tolist(),format_func=lambda x: centers.loc[centers.CenterID==x,'CenterName'].iloc[0])
            with st.form('reserve'):
                batch=st.number_input('Inventory ID',min_value=1,step=1); qty=st.number_input('Reserve quantity',min_value=1,step=1); hours=st.number_input('Duration (hours)',1,168,24); confirm=st.checkbox('Confirm reservation'); submit=st.form_submit_button('Commit reservation')
            if submit and confirm: st.success(str(db.reserve(batch,center,qty,hours)))
            elif submit: st.info('Confirmation required.')
    elif page=='Shipments':
        d=db.shipments(); st.caption('Latest 200 shipments'); table(d); download(d,'shipments')
        st.plotly_chart(px.bar(db.query('SELECT Status,COUNT_BIG(*) AS Total FROM Shipments GROUP BY Status'),x='Status',y='Total',color='Status'),use_container_width=True)
    elif page=='Node health':
        st.caption('Three local MongoDB processes; logical city labels, not geographic deployments.')
        st.button('Refresh node health'); d=db.node_health(); table(d)
        for c,(_,r) in zip(st.columns(3),d.iterrows()): c.metric(r.Center,r.Role)
    else:
        st.caption('Previously measured experimental evidence, not live benchmarks.')
        zpath=Path('allocation_conflict_results.zip')
        if zpath.exists():
            with zipfile.ZipFile(zpath) as z: d=pd.read_csv(z.open('comparison.csv'))
            st.subheader('Allocation policy simulation'); table(d)
        else: st.info('Place allocation_conflict_results.zip in the project root to view the simulation.')
        for p in sorted(Path('.').glob('*results*.zip')):
            st.download_button(p.name,p.read_bytes(),p.name,'application/zip',key=str(p))
except Exception as exc:
    st.error(f'Operation failed: {exc}')
    st.info('Check database connectivity and input values. For write failures, verify database state before retrying.')
