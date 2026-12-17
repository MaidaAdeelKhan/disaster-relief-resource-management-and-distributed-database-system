import random
import time

from datetime import datetime, timedelta

from config.db_connection import get_connection
from config.settings import SEED, BATCH_SIZE

random.seed(SEED + 4)

TARGET_SHIPMENTS = 50000
REFERENCE_DATE = datetime(2026, 12, 9)

conn = get_connection()
cursor = conn.cursor()
cursor.fast_executemany = True

start_time = time.perf_counter()

try:

    # Prevent duplicate generation
    cursor.execute("SELECT COUNT(*) FROM Shipments")

    if cursor.fetchone()[0] > 0:
        raise RuntimeError(
            "Shipments already contains data."
        )

    # Retrieve eligible allocations
    cursor.execute("""
        SELECT
            AllocationID,
            QuantityAllocated,
            AllocationDate
        FROM Allocations
        WHERE Status = 'Confirmed'
        AND AllocationDate <= ?
        ORDER BY AllocationID
    """, REFERENCE_DATE)

    allocations = cursor.fetchall()

    print("Eligible allocations:", len(allocations))

    if len(allocations) < TARGET_SHIPMENTS:
        raise RuntimeError(
            "Insufficient allocations for 50000 shipments."
        )

    selected = random.sample(
        allocations,
        TARGET_SHIPMENTS
    )

    # Exact shipment status distribution
    statuses = (
        ["Delivered"] * 25000
        + ["InTransit"] * 12500
        + ["Scheduled"] * 7500
        + ["Delayed"] * 5000
    )

    random.shuffle(statuses)

    drivers = [
        "Ahmed Ali",
        "Muhammad Usman",
        "Bilal Khan",
        "Hamza Ahmed",
        "Ali Raza",
        "Hassan Malik",
        "Umar Farooq",
        "Abdullah Khan",
        "Saad Ahmed",
        "Zain Ali"
    ]

    shipments = []
    allocation_updates = []

    for index, row in enumerate(selected):

        allocation_id = row[0]
        quantity = row[1]
        allocation_date = row[2]

        status = statuses[index]

        tracking_number = (
            f"RESQ-SHP-{index + 1:07d}"
        )

        vehicle_number = (
            f"{random.choice(['LEA', 'MUL', 'RWP'])}-"
            f"{random.randint(1000, 9999)}"
        )

        driver = random.choice(drivers)

        dispatch_date = None
        expected_delivery = None
        actual_delivery = None

        if status == "Delivered":

            dispatch_date = (
                allocation_date
                + timedelta(
                    hours=random.randint(1, 12)
                )
            )

            expected_delivery = (
                dispatch_date
                + timedelta(
                    hours=random.randint(12, 24)
                )
            )

            actual_delivery = (
                dispatch_date
                + timedelta(
                    hours=random.randint(6, 36)
                )
            )

            if actual_delivery > REFERENCE_DATE:
                raise RuntimeError(
                    "Delivery exceeds reference date."
                )

            allocation_status = "Delivered"

        elif status == "InTransit":

            dispatch_date = (
                REFERENCE_DATE
                - timedelta(
                    hours=random.randint(1, 12)
                )
            )

            expected_delivery = (
                REFERENCE_DATE
                + timedelta(
                    hours=random.randint(6, 48)
                )
            )

            allocation_status = "Dispatched"

        elif status == "Delayed":

            dispatch_date = (
                REFERENCE_DATE
                - timedelta(hours=48)
            )

            expected_delivery = (
                REFERENCE_DATE
                - timedelta(
                    hours=random.randint(1, 24)
                )
            )

            allocation_status = "Dispatched"

        else:

            # Scheduled but not yet dispatched
            expected_delivery = (
                REFERENCE_DATE
                + timedelta(
                    hours=random.randint(24, 72)
                )
            )

            allocation_status = "Confirmed"

        if (
            dispatch_date is not None
            and dispatch_date < allocation_date
        ):
            raise RuntimeError(
                "Dispatch precedes allocation."
            )

        shipments.append((
            allocation_id,
            tracking_number,
            vehicle_number,
            driver,
            quantity,
            dispatch_date,
            expected_delivery,
            actual_delivery,
            status
        ))

        allocation_updates.append((
            allocation_status,
            allocation_id
        ))

    # Insert shipment records
    insert_query = """
        INSERT INTO Shipments (
            AllocationID,
            TrackingNumber,
            VehicleNumber,
            DriverName,
            QuantityShipped,
            DispatchDate,
            ExpectedDelivery,
            ActualDelivery,
            Status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    for i in range(
        0, len(shipments), BATCH_SIZE
    ):

        cursor.executemany(
            insert_query,
            shipments[i:i + BATCH_SIZE]
        )

        print(
            f"Shipments: "
            f"{min(i + BATCH_SIZE, len(shipments))}"
            f" / {len(shipments)}"
        )

    # Update corresponding allocation statuses
    update_query = """
        UPDATE Allocations
        SET Status = ?
        WHERE AllocationID = ?
    """

    for i in range(
        0, len(allocation_updates), BATCH_SIZE
    ):

        cursor.executemany(
            update_query,
            allocation_updates[i:i + BATCH_SIZE]
        )

    # Update emergency request statuses
    cursor.execute("""
        ;WITH ItemSummary AS (
            SELECT
                ri.RequestID,
                ri.RequestItemID,
                ri.QuantityRequested,

                SUM(CASE
                    WHEN a.Status IN (
                        'Confirmed',
                        'Dispatched',
                        'Delivered'
                    )
                    THEN a.QuantityAllocated
                    ELSE 0
                END) AS Allocated,

                SUM(CASE
                    WHEN a.Status IN (
                        'Dispatched',
                        'Delivered'
                    )
                    THEN a.QuantityAllocated
                    ELSE 0
                END) AS Dispatched,

                SUM(CASE
                    WHEN a.Status = 'Delivered'
                    THEN a.QuantityAllocated
                    ELSE 0
                END) AS Delivered

            FROM RequestItems ri
            LEFT JOIN Allocations a
                ON ri.RequestItemID = a.RequestItemID

            GROUP BY
                ri.RequestID,
                ri.RequestItemID,
                ri.QuantityRequested
        ),
        RequestSummary AS (
            SELECT
                RequestID,
                SUM(QuantityRequested) AS Required,
                SUM(Allocated) AS Allocated,
                SUM(Dispatched) AS Dispatched,
                SUM(Delivered) AS Delivered
            FROM ItemSummary
            GROUP BY RequestID
        )
        UPDATE er
        SET Status =
            CASE
                WHEN rs.Delivered >= rs.Required
                    THEN 'Completed'

                WHEN rs.Dispatched >= rs.Required
                    THEN 'Dispatched'

                WHEN rs.Allocated >= rs.Required
                    THEN 'Allocated'

                WHEN rs.Allocated > 0
                    THEN 'PartiallyAllocated'

                ELSE 'Pending'
            END
        FROM EmergencyRequests er
        JOIN RequestSummary rs
            ON er.RequestID = rs.RequestID
        WHERE er.Status <> 'Cancelled'
    """)

    conn.commit()

    elapsed = time.perf_counter() - start_time

    print("\nShipment generation successful!")
    print("Total shipments:", len(shipments))
    print("Delivered:", statuses.count("Delivered"))
    print("InTransit:", statuses.count("InTransit"))
    print("Scheduled:", statuses.count("Scheduled"))
    print("Delayed:", statuses.count("Delayed"))
    print("Execution time:", round(elapsed, 2), "seconds")

except Exception as e:

    conn.rollback()

    print("Error:", e)
    print("Transaction rolled back.")

    raise

finally:

    cursor.close()
    conn.close()