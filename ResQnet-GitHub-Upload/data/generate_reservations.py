import random
import time
import uuid

from collections import defaultdict
from datetime import datetime, timedelta

from config.db_connection import get_connection
from config.settings import SEED, BATCH_SIZE

random.seed(SEED + 5)

REFERENCE_DATE = datetime(2026, 12, 9)

conn = get_connection()
cursor = conn.cursor()
cursor.fast_executemany = True

start_time = time.perf_counter()

try:

    # Prevent duplicate generation
    cursor.execute("SELECT COUNT(*) FROM Reservations")

    if cursor.fetchone()[0] > 0:
        raise RuntimeError(
            "Reservations already contains data."
        )

    # Retrieve relief centers
    cursor.execute("""
        SELECT CenterID
        FROM ReliefCenters
        ORDER BY CenterID
    """)

    centers = [
        row[0] for row in cursor.fetchall()
    ]

    # Retrieve eligible inventory
    cursor.execute("""
        SELECT
            InventoryID,
            CenterID,
            QuantityAvailable,
            QuantityReserved,
            ExpiryDate,
            ReceivedDate
        FROM Inventory
        WHERE QuantityAvailable > QuantityReserved
        AND ReceivedDate <= ?
        AND (
            ExpiryDate IS NULL
            OR ExpiryDate > ?
        )
        ORDER BY InventoryID
    """, REFERENCE_DATE.date(),
         REFERENCE_DATE.date())

    inventory = {}

    for row in cursor.fetchall():

        inventory[row[0]] = {
            "center": row[1],
            "available": row[2],
            "reserved": row[3],
            "expiry": row[4],
            "received": row[5]
        }

    inventory_ids = list(inventory)

    print("Eligible inventory batches:",
          len(inventory_ids))

    reservations = []
    changed_inventory = set()

    counts = defaultdict(int)

    def generate_key():

        return str(
            uuid.UUID(
                int=random.getrandbits(128),
                version=4
            )
        )

    def select_center(stock):

        # Prefer local reservations
        if random.random() < 0.70:
            return stock["center"]

        return random.choice([
            center for center in centers
            if center != stock["center"]
        ])

    # =====================================
    # 1. Generate active reservations
    # =====================================

    candidates = inventory_ids.copy()

    random.shuffle(candidates)

    while counts["Active"] < 10000:

        if not candidates:
            raise RuntimeError(
                "Insufficient free stock for active reservations."
            )

        inventory_id = candidates.pop()

        stock = inventory[inventory_id]

        free_quantity = (
            stock["available"]
            - stock["reserved"]
        )

        if free_quantity <= 0:
            continue

        quantity = random.randint(
            1,
            min(free_quantity, 10)
        )

        reserved_at = REFERENCE_DATE - timedelta(
            hours=random.randint(1, 24)
        )

        received_at = datetime.combine(
            stock["received"],
            datetime.min.time()
        )

        reserved_at = max(
            reserved_at,
            received_at
        )

        expires_at = REFERENCE_DATE + timedelta(
            hours=random.randint(24, 72)
        )

        # Reservation must not exceed stock expiry
        if stock["expiry"] is not None:

            expiry_limit = datetime.combine(
                stock["expiry"],
                datetime.min.time()
            )

            expires_at = min(
                expires_at,
                expiry_limit
            )

        if expires_at <= REFERENCE_DATE:
            continue

        reservations.append((
            inventory_id,
            select_center(stock),
            generate_key(),
            quantity,
            0,
            reserved_at,
            expires_at,
            "Active"
        ))

        stock["reserved"] += quantity

        changed_inventory.add(inventory_id)

        counts["Active"] += 1

        # Reuse batch only if free stock remains
        if stock["available"] > stock["reserved"]:
            candidates.insert(0, inventory_id)

    print("Active reservations generated: 10000")

    # =====================================
    # 2. Generate historical reservations
    # =====================================

    historical_ids = [
        inventory_id
        for inventory_id, stock in inventory.items()
        if stock["received"] <= (
            REFERENCE_DATE.date()
            - timedelta(days=4)
        )
    ]

    if not historical_ids:
        raise RuntimeError(
            "No eligible historical inventory."
        )

    for status in ["Expired", "Released"]:

        for _ in range(10000):

            inventory_id = random.choice(
                historical_ids
            )

            stock = inventory[inventory_id]

            quantity = random.randint(
                1,
                min(stock["available"], 10)
            )

            received_at = datetime.combine(
                stock["received"],
                datetime.min.time()
            )

            reserved_at = max(
                received_at,
                REFERENCE_DATE - timedelta(
                    days=random.randint(4, 30)
                )
            )

            expires_at = reserved_at + timedelta(
                hours=random.randint(24, 72)
            )

            reservations.append((
                inventory_id,
                select_center(stock),
                generate_key(),
                quantity,
                0,
                reserved_at,
                expires_at,
                status
            ))

            counts[status] += 1

        print(
            f"{status} reservations generated: 10000"
        )

    # =====================================
    # 3. Insert reservation records
    # =====================================

    insert_query = """
        INSERT INTO Reservations (
            InventoryID,
            CenterID,
            ReservationKey,
            ReservedQuantity,
            UsedQuantity,
            ReservedAt,
            ExpiresAt,
            Status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """

    for i in range(
        0, len(reservations), BATCH_SIZE
    ):

        cursor.executemany(
            insert_query,
            reservations[i:i + BATCH_SIZE]
        )

        print(
            f"Reservations: "
            f"{min(i + BATCH_SIZE, len(reservations))}"
            f" / {len(reservations)}"
        )

    # =====================================
    # 4. Update reserved inventory
    # =====================================

    updates = [
        (
            inventory[inventory_id]["reserved"],
            REFERENCE_DATE,
            inventory_id
        )
        for inventory_id
        in sorted(changed_inventory)
    ]

    update_query = """
        UPDATE Inventory
        SET QuantityReserved = ?,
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

    # Commit both operations together
    conn.commit()

    elapsed = time.perf_counter() - start_time

    print("\nReservation generation successful!")
    print("Total reservations:", len(reservations))
    print("Active:", counts["Active"])
    print("Expired:", counts["Expired"])
    print("Released:", counts["Released"])
    print("Updated inventory batches:", len(updates))
    print("Execution time:", round(elapsed, 2), "seconds")

except Exception as e:

    conn.rollback()

    print("Error:", e)
    print("Transaction rolled back.")

    raise

finally:

    cursor.close()
    conn.close()