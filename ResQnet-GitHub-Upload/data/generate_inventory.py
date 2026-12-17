import random
import time
from datetime import datetime, timedelta

from config.db_connection import get_connection
from config.settings import SEED, BATCH_SIZE

random.seed(SEED + 1)

BASE_DATE = datetime(2026, 12, 1).date()

conn = get_connection()
cursor = conn.cursor()
cursor.fast_executemany = True

start_time = time.perf_counter()

try:

    # Prevent duplicate generation
    cursor.execute("SELECT COUNT(*) FROM Inventory")

    if cursor.fetchone()[0] > 0:
        raise RuntimeError("Inventory already contains data.")

    # Retrieve existing relief centers
    cursor.execute("""
        SELECT CenterID
        FROM ReliefCenters
        ORDER BY CenterID
    """)

    centers = [row[0] for row in cursor.fetchall()]

    # Retrieve resources and their categories
    cursor.execute("""
        SELECT
            r.ResourceID,
            r.IsPerishable,
            c.CategoryName
        FROM Resources r
        JOIN ResourceCategories c
            ON r.CategoryID = c.CategoryID
        ORDER BY r.ResourceID
    """)

    resources = cursor.fetchall()

    # Quantity ranges based on resource category
    quantity_ranges = {
        "Food": (100, 500),
        "Water": (100, 1000),
        "Medicine": (20, 200),
        "Shelter": (10, 100),
        "Rescue Equipment": (5, 50),
        "Power Equipment": (2, 30),
        "Fuel": (100, 500),
        "Vehicles": (1, 3)
    }

    inventory = []

    for center_id in centers:

        for resource_id, perishable, category in resources:

            for batch in range(1, 21):

                low, high = quantity_ranges[category]

                quantity = random.randint(low, high)

                # Introduce stock shortages
                stock_condition = random.random()

                if stock_condition < 0.03:
                    quantity = 0

                elif stock_condition < 0.10:
                    quantity = random.randint(1, 5)

                # Generate receiving date
                received = BASE_DATE - timedelta(
                    days=random.randint(1, 365)
                )

                expiry = None

                if perishable:

                    condition = random.random()

                    # Approximately 10% expired batches
                    if condition < 0.10:

                        expiry = BASE_DATE - timedelta(
                            days=random.randint(1, 90)
                        )

                        if expiry < received:
                            received = expiry - timedelta(
                                days=random.randint(30, 90)
                            )

                    # Approximately 15% near-expiry batches
                    elif condition < 0.25:

                        expiry = BASE_DATE + timedelta(
                            days=random.randint(1, 30)
                        )

                    # Remaining valid batches
                    else:

                        expiry = BASE_DATE + timedelta(
                            days=random.randint(31, 730)
                        )

                batch_number = (
                    f"C{center_id}-"
                    f"R{resource_id}-"
                    f"B{batch:03d}"
                )

                inventory.append((
                    center_id,
                    resource_id,
                    batch_number,
                    quantity,
                    0,
                    expiry,
                    received,
                    BASE_DATE
                ))

    # Bulk insertion
    query = """
        INSERT INTO Inventory (
            CenterID,
            ResourceID,
            BatchNumber,
            QuantityAvailable,
            QuantityReserved,
            ExpiryDate,
            ReceivedDate,
            LastUpdated
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """

    for i in range(0, len(inventory), BATCH_SIZE):

        batch = inventory[i:i + BATCH_SIZE]

        cursor.executemany(query, batch)

        print(
            f"Processed {min(i + BATCH_SIZE, len(inventory))}"
            f" / {len(inventory)} records"
        )

    conn.commit()

    elapsed = time.perf_counter() - start_time

    print("\nInventory generated successfully!")
    print("Total records:", len(inventory))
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