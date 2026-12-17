import random
import time
import json

from datetime import datetime, timedelta

from config.db_connection import get_connection
from config.settings import SEED, BATCH_SIZE

random.seed(SEED + 6)

conn = get_connection()
cursor = conn.cursor()
cursor.fast_executemany = True

start_time = time.perf_counter()

logs = []


def add_log(center_id, table_name, record_id,
            operation, new_values, log_date, details):

    logs.append((
        center_id,
        table_name,
        record_id,
        operation,
        None,
        json.dumps(new_values),
        f"simulation_center_{center_id}",
        log_date,
        details
    ))


try:

    # Prevent duplicate generation
    cursor.execute("SELECT COUNT(*) FROM AuditLogs")

    if cursor.fetchone()[0] > 0:
        raise RuntimeError(
            "AuditLogs already contains data."
        )

    # =====================================
    # 1. Emergency request logs
    # =====================================

    cursor.execute("""
        SELECT
            RequestID,
            CenterID,
            Priority,
            ReceivedAt
        FROM EmergencyRequests
        ORDER BY RequestID
    """)

    rows = random.sample(
        cursor.fetchall(), 35000
    )

    for request_id, center_id, priority, received in rows:

        add_log(
            center_id,
            "EmergencyRequests",
            request_id,
            "INSERT",
            {
                "RequestID": request_id,
                "Priority": priority,
                "Status": "Pending"
            },
            received,
            "Emergency request received"
        )

    print("Request logs generated: 35000")

    # =====================================
    # 2. Allocation logs
    # =====================================

    cursor.execute("""
        SELECT
            a.AllocationID,
            i.CenterID,
            a.InventoryID,
            a.QuantityAllocated,
            a.AllocationDate,
            a.AllocationMode
        FROM Allocations a
        JOIN Inventory i
            ON a.InventoryID = i.InventoryID
        ORDER BY a.AllocationID
    """)

    rows = random.sample(
        cursor.fetchall(), 30000
    )

    for row in rows:

        add_log(
            row[1],
            "Allocations",
            row[0],
            "ALLOCATE",
            {
                "AllocationID": row[0],
                "InventoryID": row[2],
                "QuantityAllocated": row[3],
                "AllocationMode": row[5]
            },
            row[4],
            "Resources allocated to emergency request"
        )

    print("Allocation logs generated: 30000")

    # =====================================
    # 3. Shipment logs
    # =====================================

    cursor.execute("""
        SELECT
            s.ShipmentID,
            i.CenterID,
            s.TrackingNumber,
            s.QuantityShipped,
            a.AllocationDate
        FROM Shipments s
        JOIN Allocations a
            ON s.AllocationID = a.AllocationID
        JOIN Inventory i
            ON a.InventoryID = i.InventoryID
        ORDER BY s.ShipmentID
    """)

    rows = random.sample(
        cursor.fetchall(), 20000
    )

    for row in rows:

        add_log(
            row[1],
            "Shipments",
            row[0],
            "INSERT",
            {
                "ShipmentID": row[0],
                "TrackingNumber": row[2],
                "QuantityShipped": row[3]
            },
            row[4],
            "Synthetic shipment creation event"
        )

    print("Shipment logs generated: 20000")

    # =====================================
    # 4. Active reservation logs
    # =====================================

    cursor.execute("""
        SELECT
            ReservationID,
            CenterID,
            InventoryID,
            ReservedQuantity,
            ReservedAt
        FROM Reservations
        WHERE Status = 'Active'
        ORDER BY ReservationID
    """)

    rows = cursor.fetchall()

    if len(rows) != 10000:
        raise RuntimeError(
            "Expected 10000 active reservations."
        )

    for row in rows:

        add_log(
            row[1],
            "Reservations",
            row[0],
            "RESERVE",
            {
                "ReservationID": row[0],
                "InventoryID": row[2],
                "ReservedQuantity": row[3],
                "Status": "Active"
            },
            row[4],
            "Resource quota reserved"
        )

    print("Reservation logs generated: 10000")

    # =====================================
    # 5. Released reservation logs
    # =====================================

    cursor.execute("""
        SELECT
            ReservationID,
            CenterID,
            InventoryID,
            ReservedQuantity,
            ReservedAt,
            ExpiresAt
        FROM Reservations
        WHERE Status = 'Released'
        ORDER BY ReservationID
    """)

    rows = random.sample(
        cursor.fetchall(), 5000
    )

    for row in rows:

        # Simulated release before expiry
        release_date = row[4] + (
            row[5] - row[4]
        ) / 2

        add_log(
            row[1],
            "Reservations",
            row[0],
            "RELEASE",
            {
                "ReservationID": row[0],
                "InventoryID": row[2],
                "ReleasedQuantity": row[3],
                "Status": "Released"
            },
            release_date,
            "Unused resource quota released"
        )

    print("Release logs generated: 5000")

    # =====================================
    # 6. Insert audit logs
    # =====================================

    assert len(logs) == 100000

    # Sort events chronologically
    logs.sort(key=lambda row: row[7])

    insert_query = """
        INSERT INTO AuditLogs (
            CenterID,
            TableName,
            RecordID,
            Operation,
            OldValues,
            NewValues,
            PerformedBy,
            LogDate,
            Details
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    for i in range(0, len(logs), BATCH_SIZE):

        cursor.executemany(
            insert_query,
            logs[i:i + BATCH_SIZE]
        )

        print(
            f"AuditLogs: "
            f"{min(i + BATCH_SIZE, len(logs))}"
            f" / {len(logs)}"
        )

    conn.commit()

    elapsed = time.perf_counter() - start_time

    print("\nAudit log generation successful!")
    print("Total audit logs:", len(logs))
    print("Execution time:", round(elapsed, 2), "seconds")
    print("Base seed:", SEED)

except Exception as e:

    conn.rollback()

    print("Error:", e)
    print("Transaction rolled back.")

    raise

finally:

    cursor.close()
    conn.close()