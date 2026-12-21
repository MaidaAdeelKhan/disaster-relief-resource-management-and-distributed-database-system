# ResQNet: Disaster Relief Resource Management and Distributed Database System

A Streamlit dashboard backed by SQL Server and a 3-node MongoDB replica set.

## Why these commands are needed

**The database files are not included in this repository.** The `ResQNet` SQL Server database (its data, log and backup files) and the MongoDB data folders could not be uploaded. You rebuild them on your own computer with the SQL scripts, Python data generators and commands below.

> **Run all commands in Windows PowerShell, not Command Prompt.** The prompt should start with `PS`. Paste each multi-line block whole.

## Requirements

- Windows
- Python 3.12 or newer
- SQL Server Express (instance name `SQLEXPRESS`)
- ODBC Driver 17 for SQL Server
- `sqlcmd`
- MongoDB Community Server and `mongosh`

## 1. Open the project folder

Download and extract the ZIP (or clone the repository), then go to the folder that contains `requirements.txt`. Change the path to match your computer:

```powershell
cd "C:\path\to\ResQnet-GitHub-Upload"
```

Run every command below from this folder.

## 2. Install the Python packages

```powershell
Set-ExecutionPolicy -Scope Process RemoteSigned
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 3. Check SQL Server

```powershell
sqlcmd -S .\SQLEXPRESS -E -C -Q "SELECT @@VERSION"
Get-OdbcDriver -Name "*SQL Server*" | Select-Object Name, Platform
```

Only if you have ODBC Driver 18 and **not** 17, run:

```powershell
(Get-Content config\db_connection.py) -replace 'ODBC Driver 17 for SQL Server};', 'ODBC Driver 18 for SQL Server};TrustServerCertificate=yes;' | Set-Content config\db_connection.py
```

## 4. Build the database (first time only)

If the `ResQNet` database already exists with data, skip to step 7.

### Create the database and tables

```powershell
foreach ($f in "01_create_database","02_foundation_tables","03_operational_tables","04_logistics_control_tables") {
  sqlcmd -S .\SQLEXPRESS -E -C -I -b -i "database\$f.sql"
  if ($LASTEXITCODE) { break }
}
python -m config.db_connection
```

### Generate the data (order matters)

```powershell
foreach ($s in "foundation","inventory","requests","allocations","shipments","reservations","audit_logs") {
  python -m "data.generate_$s"
  if ($LASTEXITCODE) { break }
}
```

### Add the views, function, procedures and triggers

```powershell
foreach ($f in "13_storage_capacity_correction","16_views","17_user_defined_function","18_stored_procedures","19_triggers") {
  sqlcmd -S .\SQLEXPRESS -E -C -I -b -i "database\$f.sql"
  if ($LASTEXITCODE) { break }
}
```

## 5. Check the data

```powershell
sqlcmd -S .\SQLEXPRESS -E -C -d ResQNet -Q "SET NOCOUNT ON; SELECT t.name, SUM(p.rows) AS row_count FROM sys.tables t JOIN sys.partitions p ON p.object_id=t.object_id AND p.index_id IN (0,1) GROUP BY t.name ORDER BY t.name"
sqlcmd -S .\SQLEXPRESS -E -C -d ResQNet -Q "SET NOCOUNT ON; SELECT name, type_desc FROM sys.objects WHERE type IN ('V','P','FN','IF','TF','TR') AND is_ms_shipped=0"
```

Expected: 30,000 inventory batches, 100,000 requests, 200,000 request items, 120,000 allocations, 50,000 shipments, 30,000 reservations, and 2 views, 1 function, 2 procedures and 2 triggers.

## 6. Set up the MongoDB replica set (first time only)

Start the three nodes:

```powershell
foreach ($p in 27018,27019,27020) {
  New-Item -ItemType Directory -Force "C:\resqnet-mongo\$p" | Out-Null
  Start-Process mongod -ArgumentList "--replSet ResQNetRS --port $p --dbpath C:\resqnet-mongo\$p --bind_ip localhost"
}
```

If `mongod` is not recognized, add MongoDB's `bin` folder to your PATH. Then initialize the replica set once:

```powershell
mongosh --port 27018 --eval 'rs.initiate({_id:"ResQNetRS",members:[{_id:0,host:"localhost:27018"},{_id:1,host:"localhost:27019"},{_id:2,host:"localhost:27020"}]})'
```

## 7. Run the application (every time)

After a restart, start MongoDB again (the replica set does not need to be initialized again):

```powershell
foreach ($p in 27018,27019,27020) {
  Start-Process mongod -ArgumentList "--replSet ResQNetRS --port $p --dbpath C:\resqnet-mongo\$p --bind_ip localhost"
}
```

Then test and launch:

```powershell
Set-ExecutionPolicy -Scope Process RemoteSigned
.\.venv\Scripts\Activate.ps1
python test_backend.py
streamlit run resqnet_complete.py
```

Expected: `6/6 tests passed`. Open http://localhost:8501. Press `Ctrl+C` to stop the app.

## 8. Optional experiments

These are not needed to run the app. Some create temporary databases, tables or test records, or take backups, so run them one at a time on a local test setup only.

### Query optimization and indexing

```powershell
python run_optimization.py
python run_index_experiments.py
python finish_phase6.py
```

### Transactions and concurrency

```powershell
python run_transaction_basics.py
python run_transaction_schedules.py
python run_isolation_experiments.py
python run_deadlock_experiments.py
python run_timestamp_protocols.py
python run_allocation_conflicts.py
```

### Recovery

```powershell
python run_recovery_log.py
python run_backup_recovery.py
```

### Distributed database (MongoDB must be running)

```powershell
python run_replication_experiments.py
python run_nosql_experiments.py
python run_fragmentation.py
python run_distributed_joins.py
python run_distributed_transactions.py
python run_network_isolation_fixed.py
```

### Load test

```powershell
python run_final_load.py
```
