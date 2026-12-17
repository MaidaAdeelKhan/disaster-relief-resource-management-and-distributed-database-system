import random
import time
import uuid
from datetime import datetime, timedelta

from config.db_connection import get_connection
from config.settings import SEED, BATCH_SIZE

random.seed(SEED + 2)

BASE_DATE = datetime(2026, 12, 1)

TOTAL_REQUESTS = 100000
TOTAL_ITEMS = 200000
TOTAL_DELAYED = 10000
HOT_ITEMS = 80000

conn = get_connection()
cursor = conn.cursor()
cursor.fast_executemany = True

start_time = time.perf_counter()


def generate_uuid():
    return str(
        uuid.UUID(
            int=random.getrandbits(128),
            version=4
        )
    )


def bulk_insert(query, records, table_name):

    for i in range(0, len(records), BATCH_SIZE):

        batch = records[i:i + BATCH_SIZE]

        cursor.executemany(query, batch)

        print(
            f"{table_name}: "
            f"{min(i + BATCH_SIZE, len(records))}"
            f" / {len(records)}"
        )


try:

    # Prevent duplicate generation
    for table in ["EmergencyRequests", "RequestItems"]:

        cursor.execute(f"SELECT COUNT(*) FROM {table}")

        if cursor.fetchone()[0] > 0:
            raise RuntimeError(
                f"{table} already contains data."
            )

    # ----------------------------------------
    # Retrieve relief centers
    # ----------------------------------------

    cursor.execute("""
        SELECT CenterID, Region
        FROM ReliefCenters
        ORDER BY CenterID
    """)

    centers = {
        row[1]: row[0]
        for row in cursor.fetchall()
    }

    # Assign districts to regional centers
    district_mapping = {
        "Lahore": "Lahore",
        "Kasur": "Lahore",
        "Sialkot": "Lahore",
        "Jhang": "Multan",
        "Multan": "Multan",
        "Muzaffargarh": "Multan",
        "Rajanpur": "Multan",
        "Bahawalpur": "Multan",
        "Rawalpindi": "Rawalpindi",
        "Attock": "Rawalpindi"
    }

    # ----------------------------------------
    # Retrieve affected areas and disasters
    # ----------------------------------------

    cursor.execute("""
        SELECT
            a.AreaID,
            a.District,
            d.StartDate,
            d.EndDate
        FROM AffectedAreas a
        JOIN Disasters d
            ON a.DisasterID = d.DisasterID
        ORDER BY a.AreaID
    """)

    areas = cursor.fetchall()

    # ----------------------------------------
    # Retrieve resources
    # ----------------------------------------

    cursor.execute("""
        SELECT
            r.ResourceID,
            r.ResourceName,
            c.CategoryName
        FROM Resources r
        JOIN ResourceCategories c
            ON r.CategoryID = c.CategoryID
        ORDER BY r.ResourceID
    """)

    resources = cursor.fetchall()

    hot_names = [
        "Emergency Generator",
        "Drinking Water Bottle",
        "Emergency Tent",
        "First Aid Kit",
        "Emergency Food Pack"
    ]

    hot_ids = [
        row[0] for row in resources
        if row[1] in hot_names
    ]

    cold_ids = [
        row[0] for row in resources
        if row[1] not in hot_names
    ]

    resource_categories = {
        row[0]: row[2]
        for row in resources
    }

    assert len(hot_ids) == 5
    assert len(cold_ids) == 495

    # ----------------------------------------
    # Generate EmergencyRequests
    # ----------------------------------------

    delayed_indices = set(
        random.sample(
            range(TOTAL_REQUESTS),
            TOTAL_DELAYED
        )
    )

    descriptions = [
        "Emergency supplies required",
        "Urgent relief assistance requested",
        "Resource shortage reported",
        "Field team requested replenishment",
        "Disaster response support required",
        "Temporary shelter assistance needed"
    ]

    requests = []

    for i in range(TOTAL_REQUESTS):

        area_id, district, disaster_start, disaster_end = (
            random.choice(areas)
        )

        center_id = centers[
            district_mapping[district]
        ]

        priority = random.choices(
            [1, 2, 3, 4, 5],
            weights=[5, 10, 30, 35, 20],
            k=1
        )[0]

        latest_date = min(
            disaster_end or BASE_DATE,
            BASE_DATE
        )

        duration = max(
            0,
            int(
                (latest_date - disaster_start)
                .total_seconds()
            )
        )

        request_date = (
            disaster_start
            + timedelta(
                seconds=random.randint(0, duration)
            )
        )

        # Delayed records
        if i in delayed_indices:

            received_at = request_date + timedelta(
                hours=random.randint(24, 72)
            )

        else:

            received_at = request_date + timedelta(
                minutes=random.randint(0, 60)
            )

        deadline_hours = {
            5: 6,
            4: 12,
            3: 24,
            2: 48,
            1: 72
        }

        required_by = request_date + timedelta(
            hours=deadline_hours[priority]
        )

        requests.append((
            area_id,
            center_id,
            generate_uuid(),
            priority,
            request_date,
            received_at,
            required_by,
            "Pending",
            random.choice(descriptions)
        ))

    request_query = """
        INSERT INTO EmergencyRequests (
            AreaID,
            CenterID,
            RequestKey,
            Priority,
            RequestDate,
            ReceivedAt,
            RequiredBy,
            Status,
            Description
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    bulk_insert(
        request_query,
        requests,
        "EmergencyRequests"
    )

    # Retrieve actual request IDs
    cursor.execute("""
        SELECT RequestID
        FROM EmergencyRequests
        ORDER BY RequestID
    """)

    request_ids = [
        row[0] for row in cursor.fetchall()
    ]

    # ----------------------------------------
    # Generate exact hot-key skew
    # ----------------------------------------

    hot_pool = []

    for resource_id in hot_ids:

        hot_pool.extend(
            [resource_id] * 16000
        )

    random.shuffle(hot_pool)

    # Exactly 80,000 requests receive
    # one hot resource each
    hot_request_ids = set(
        random.sample(
            request_ids,
            HOT_ITEMS
        )
    )

    # ----------------------------------------
    # Generate RequestItems
    # ----------------------------------------

    quantity_ranges = {
        "Food": (10, 100),
        "Water": (20, 200),
        "Medicine": (5, 30),
        "Shelter": (2, 20),
        "Rescue Equipment": (1, 10),
        "Power Equipment": (1, 7),
        "Fuel": (10, 100),
        "Vehicles": (1, 2)
    }

    items = []

    for request_id in request_ids:

        if request_id in hot_request_ids:

            selected_resources = [
                hot_pool.pop(),
                random.choice(cold_ids)
            ]

        else:

            selected_resources = random.sample(
                cold_ids, 2
            )

        for resource_id in selected_resources:

            category = resource_categories[
                resource_id
            ]

            low, high = quantity_ranges[category]

            quantity = random.randint(low, high)

            items.append((
                request_id,
                resource_id,
                quantity
            ))

    assert len(items) == TOTAL_ITEMS
    assert len(hot_pool) == 0

    item_query = """
        INSERT INTO RequestItems (
            RequestID,
            ResourceID,
            QuantityRequested
        )
        VALUES (?, ?, ?)
    """

    bulk_insert(
        item_query,
        items,
        "RequestItems"
    )

    conn.commit()

    elapsed = time.perf_counter() - start_time

    print("\nRequest generation successful!")
    print("Emergency requests:", len(requests))
    print("Request items:", len(items))
    print("Hot resource items:", HOT_ITEMS)
    print("Delayed requests:", len(delayed_indices))
    print("Hot resource percentage:", 40.0)
    print("Delayed request percentage:", 10.0)
    print("Base seed:", SEED)
    print("Execution time:", round(elapsed, 2), "seconds")

except Exception as e:

    conn.rollback()

    print("Error:", e)
    print("Transaction rolled back.")

    raise

finally:

    cursor.close()
    conn.close()