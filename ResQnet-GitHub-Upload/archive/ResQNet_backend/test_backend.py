from backend import service as s

def main():
    tests=[('Overview',s.overview),('Center summary',s.center_summary),('Inventory',s.inventory),('Requests',s.requests),('Shipments',s.shipments),('MongoDB nodes',s.node_health)]
    failed=0
    for name,fn in tests:
        try:
            df=fn(); print(f'\n{name}: {len(df)} rows'); print(df.head(3).to_string(index=False))
            if df.empty or (name=='MongoDB nodes' and (set(df.ReplicaSet)!={'ResQNetRS'} or list(df.Role).count('PRIMARY')!=1 or list(df.Role).count('SECONDARY')!=2)): raise RuntimeError('Unexpected result')
            print('PASS')
        except Exception as e:
            failed+=1; print('FAIL:',e)
    print(f'\n{len(tests)-failed}/{len(tests)} tests passed')
    raise SystemExit(bool(failed))
if __name__=='__main__': main()
