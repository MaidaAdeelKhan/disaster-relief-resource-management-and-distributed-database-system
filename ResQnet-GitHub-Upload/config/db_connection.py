import pyodbc


def get_connection():
    connection_string = (
        "DRIVER={ODBC Driver 17 for SQL Server};"
        r"SERVER=.\SQLEXPRESS;"
        "DATABASE=ResQNet;"
        "Trusted_Connection=yes;"
    )

    return pyodbc.connect(connection_string)


if __name__ == "__main__":
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT DB_NAME()")
        database = cursor.fetchone()[0]

        print("Connection successful!")
        print("Connected database:", database)

        cursor.execute("SELECT COUNT(*) FROM sys.tables")
        total_tables = cursor.fetchone()[0]

        print("Total tables:", total_tables)

        cursor.close()
        conn.close()

    except pyodbc.Error as e:
        print("Connection failed!")
        print(e)