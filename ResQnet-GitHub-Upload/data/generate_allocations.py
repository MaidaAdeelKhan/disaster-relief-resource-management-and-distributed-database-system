import random
import time
import uuid

from collections import defaultdict
from datetime import datetime, timedelta

from config.db_connection import get_connection
from config.settings import SEED, BATCH_SIZE

random.seed(SEED + 3)

TARGET_ALLOCATIONS = 120000
BASE_DATE = datetime(2026, 12, 5)

conn = get_connection()
cursor = conn.cursor()
cursor.fast_executemany = True

start_time = time.perf_counter()

try:

    # Prevent duplicate generation
    cursor.execute("SELECT COUNT(*) FROM Allocations")

    if cursor.fetchone()[0] > 0:
        raise RuntimeError(
            "Allocations already contains data."
        )

    # ---------------------------------------
    # 1. Retrieve available inventory
    # ---------------------------------------

    cursor.execute("""
        SELECT
            InventoryID,
            CenterID,
            ResourceID,
            QuantityAvailable,
            QuantityReserved,
            ExpiryDate,
            ReceivedDate
        FROM Inventory
        WHERE QuantityAvailable > QuantityReserved
        AND ReceivedDate <= ?
        AND (ExpiryDate IS NULL OR ExpiryDate >= ?)
        ORDER BY InventoryID
    """, BASE_DATE.date(), BASE_DATE.date())

    inventory_rows = cursor.fetchall()

    inventory = {}
    local_stock = defaultdict(list)
    global_stock = defaultdict(list)

    for row in inventory_rows:

        inventory_id = row[0]
        center_id = row[1]
        resource_id = row[2]

        inventory[inventory_id] = {
            "quantity": row[3],
            "reserved": row[4],
            "expiry": row[5]
        }

        local_stock[
            (center_id, resource_id)
        ].append(inventory_id)

        global_stock[
            resource_id
        ].append(inventory_id)

    # FEFO: First Expiry, First Out
    def expiry_order(inventory_id):

        expiry = inventory[inventory_id]["expiry"]

        return expiry or datetime.max.date()

    for ids in local_stock.values():
        ids.sort(key=expiry_order)

    for ids in global_stock.values():
        ids.sort(key=expiry_order)

    print("Eligible inventory loaded:",
          len(inventory))

    # ---------------------------------------
    # 2. Retrieve request items
    # ---------------------------------------

    cursor.execute("""
        SELECT
            ri.RequestItemID,
            ri.RequestID,
            ri.ResourceID,
            ri.QuantityRequested,
            er.CenterID,
            er.Priority,
            er.ReceivedAt
        FROM RequestItems ri
        JOIN EmergencyRequests er
            ON ri.RequestID = er.RequestID
        WHERE er.Status = 'Pending'
        AND er.ReceivedAt <= ?
        ORDER BY
            er.Priority DESC,
            er.RequestDate ASC,
            ri.RequestItemID ASC
    """, BASE_DATE)

    request_items = cursor.fetchall()

    print("Request items loaded:",
          len(request_items))

    # ---------------------------------------
    # 3. Generate valid allocations
    # ---------------------------------------

    allocations = []
    changed_inventory = set()

    allocated_by_item = defaultdict(int)

    local_allocations = 0
    cross_center_allocations = 0

    for row in request_items:

        if len(allocations) >= TARGET_ALLOCATIONS:
            break

        item_id = row[0]
        request_id = row[1]
        resource_id = row[2]
        requested_quantity = row[3]
        center_id = row[4]

        remaining = requested_quantity

        # Prefer local inventory
        local_ids = local_stock[
            (center_id, resource_id)
        ]

        local_set = set(local_ids)

        # Use other centers when local stock
        # is insufficient
        remote_ids = [
            inventory_id
            for inventory_id
            in global_stock[resource_id]
            if inventory_id not in local_set
        ]

        candidates = local_ids + remote_ids

        for inventory_id in candidates:

            if remaining <= 0:
                break

            if len(allocations) >= TARGET_ALLOCATIONS:
                break

            stock = inventory[inventory_id]

            available = (
                stock["quantity"]
                - stock["reserved"]
            )

            if available <= 0:
                continue

            quantity = min(
                remaining,
                available
            )

            allocation_key = str(
                uuid.UUID(
                    int=random.getrandbits(128),
                    version=4
                )
            )

            allocations.append((
                item_id,
                inventory_id,
                allocation_key,
                quantity,
                BASE_DATE,
                "Centralized",
                "Confirmed"
            ))

            # Deduct allocated stock
            stock["quantity"] -= quantity

            remaining -= quantity

            allocated_by_item[item_id] += quantity

            changed_inventory.add(inventory_id)

            if inventory_id in local_set:
                local_allocations += 1
            else:
                cross_center_allocations += 1

    print("Valid allocations generated:",
          len(allocations))

    # ---------------------------------------
    # 4. Insert allocations
    # ---------------------------------------

    insert_query = """
        INSERT INTO Allocations (
            RequestItemID,
            InventoryID,
            AllocationKey,
            QuantityAllocated,
            AllocationDate,
            AllocationMode,
            Status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """

    for i in range(
        0, len(allocations), BATCH_SIZE
    ):

        batch = allocations[
            i:i + BATCH_SIZE
        ]

        cursor.executemany(
            insert_query,
            batch
        )

        print(
            f"Allocations: "
            f"{min(i + BATCH_SIZE, len(allocations))}"
            f" / {len(allocations)}"
        )

    # ---------------------------------------
    # 5. Update inventory quantities
    # ---------------------------------------

    updates = [
        (
            inventory[inventory_id]["quantity"],
            BASE_DATE,
            inventory_id
        )
        for inventory_id
        in sorted(changed_inventory)
    ]

    update_query = """
        UPDATE Inventory
        SET QuantityAvailable = ?,
            LastUpdated = ?
        WHERE InventoryID = ?
    """

    for i in range(
        0, len(updates), BATCH_SIZE
    ):

        cursor.executemany(
            update_query,
            updates[i:i + BATCH_SIZE]
        )

    print("Inventory batches updated:",
          len(updates))

    # ---------------------------------------
    # 6. Update emergency request statuses
    # ---------------------------------------

    cursor.execute("""
        ;WITH ItemAllocation AS (
            SELECT
                RequestItemID,
                SUM(QuantityAllocated) AS Allocated
            FROM Allocations
            WHERE Status = 'Confirmed'
            GROUP BY RequestItemID
        ),
        RequestSummary AS (
            SELECT
                ri.RequestID,
                SUM(ri.QuantityRequested)
                    AS TotalRequested,
                SUM(ISNULL(ia.Allocated, 0))
                    AS TotalAllocated
            FROM RequestItems ri
            LEFT JOIN ItemAllocation ia
                ON ri.RequestItemID =
                   ia.RequestItemID
            GROUP BY ri.RequestID
        )
        UPDATE er
        SET Status =
            CASE
                WHEN rs.TotalAllocated = 0
                    THEN 'Pending'

                WHEN rs.TotalAllocated >=
                     rs.TotalRequested
                    THEN 'Allocated'

                ELSE 'PartiallyAllocated'
            END
        FROM EmergencyRequests er
        JOIN RequestSummary rs
            ON er.RequestID = rs.RequestID
    """)

    # ---------------------------------------
    # 7. Commit changes
    # ---------------------------------------

    conn.commit()

    elapsed = time.perf_counter() - start_time

    print("\nAllocation generation successful!")
    print("Target allocations:",
          TARGET_ALLOCATIONS)

    print("Actual allocations:",
          len(allocations))

    print("Local allocations:",
          local_allocations)

    print("Cross-center allocations:",
          cross_center_allocations)

    print("Updated inventory batches:",
          len(updates))

    print("Execution time:",
          round(elapsed, 2), "seconds")

    print("Base seed:", SEED)

    if len(allocations) < TARGET_ALLOCATIONS:

        print(
            "Warning: Available stock was "
            "insufficient to reach the target."
        )

except Exception as e:

    conn.rollback()

    print("Error:", e)
    print("Transaction rolled back.")

    raise

finally:

    cursor.close()
    conn.close()