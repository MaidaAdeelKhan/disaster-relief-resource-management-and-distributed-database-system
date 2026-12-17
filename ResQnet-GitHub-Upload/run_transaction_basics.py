"""ResQNet ACID demonstrations using session-local temporary tables."""
import csv, json, zipfile
from pathlib import Path
from config.db_connection import get_connection

OUT = Path('evidence/transaction_basics')
OUT.mkdir(parents=True, exist_ok=True)

def main():
    conn = get_connection()
    conn.autocommit = True
    cur = conn.cursor()
    results = []
    def sql(q):
        cur.execute(q)
        rows = []
        while True:
            if cur.description:
                rows.extend(tuple(r) for r in cur.fetchall())
            if not cur.nextset():
                break
        return rows
    def state():
        return [list(r) for r in sql('SELECT CenterID, Stock FROM #ReliefStock ORDER BY CenterID;')]
    def check(name, expected, error=None):
        actual = state()
        passed = actual == expected and (error is None or '547' in error)
        results.append(dict(Test=name, Expected=json.dumps(expected), Actual=json.dumps(actual), Error=error or '', Result='PASS' if passed else 'FAIL'))
        print(name, results[-1]['Result'], actual)
    try:
        sql('SET NOCOUNT ON; SET XACT_ABORT OFF; SET IMPLICIT_TRANSACTIONS OFF;')
        sql('CREATE TABLE #ReliefStock (CenterID int PRIMARY KEY, Stock int NOT NULL CHECK (Stock >= 0));')
        sql('INSERT INTO #ReliefStock VALUES (1,100),(2,50);')
        check('Initial stock', [[1,100],[2,50]])
        sql('BEGIN TRANSACTION; UPDATE #ReliefStock SET Stock=Stock-20 WHERE CenterID=1; UPDATE #ReliefStock SET Stock=Stock+20 WHERE CenterID=2; COMMIT TRANSACTION;')
        check('Commit transfer', [[1,80],[2,70]])
        sql('BEGIN TRANSACTION; UPDATE #ReliefStock SET Stock=Stock-10 WHERE CenterID=1; ROLLBACK TRANSACTION;')
        check('Rollback partial transfer', [[1,80],[2,70]])
        sql('BEGIN TRANSACTION; UPDATE #ReliefStock SET Stock=Stock-5 WHERE CenterID=1; UPDATE #ReliefStock SET Stock=Stock+5 WHERE CenterID=2; SAVE TRANSACTION TransferSaved; UPDATE #ReliefStock SET Stock=Stock-7 WHERE CenterID=1; ROLLBACK TRANSACTION TransferSaved; COMMIT TRANSACTION;')
        check('Savepoint partial rollback', [[1,75],[2,75]])
        error = ''
        sql('BEGIN TRANSACTION; UPDATE #ReliefStock SET Stock=Stock+100 WHERE CenterID=2;')
        try:
            sql('UPDATE #ReliefStock SET Stock=Stock-100 WHERE CenterID=1;')
        except Exception as exc:
            error = str(exc)
        finally:
            sql('IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;')
        check('Constraint violation and full rollback', [[1,75],[2,75]], error)
        print('Open transactions:', sql('SELECT @@TRANCOUNT;')[0][0])
        with (OUT/'acid_results.csv').open('w',newline='',encoding='utf-8') as f:
            writer=csv.DictWriter(f,fieldnames=list(results[0])); writer.writeheader(); writer.writerows(results)
        (OUT/'summary.json').write_text(json.dumps({'tests':results,'open_transactions':sql('SELECT @@TRANCOUNT;')[0][0],'scope':'Session-local temporary table; not a durability or concurrency test'},indent=2),encoding='utf-8')
    finally:
        try: sql('IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION;')
        finally: cur.close(); conn.close()
    with zipfile.ZipFile('transaction_basics_results.zip','w',zipfile.ZIP_DEFLATED) as z:
        for name in ('acid_results.csv','summary.json'):
            z.write(OUT/name,name)
        z.write(Path(__file__),Path(__file__).name)
    print('Upload transaction_basics_results.zip')

if __name__ == '__main__':
    main()
