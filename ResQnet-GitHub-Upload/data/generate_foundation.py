import random
from datetime import datetime, timedelta

from config.db_connection import get_connection
from config.settings import SEED

random.seed(SEED)

BASE_DATE = datetime(2026, 12, 1)

conn = get_connection()
cursor = conn.cursor()
cursor.fast_executemany = True

try:

    # Prevent accidental duplicate data generation
    tables = [
        "ReliefCenters", "Disasters", "AffectedAreas",
        "ResourceCategories", "Resources"
    ]

    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM dbo.{table}")

        if cursor.fetchone()[0] > 0:
            raise RuntimeError(
                f"{table} already contains data. "
                "Generation stopped to prevent duplicates."
            )

    # -----------------------------------------
    # 1. RELIEF CENTERS
    # -----------------------------------------

    centers = [
        ("Lahore Relief Center", "Lahore",
         "Lahore, Punjab", 500000, "Online"),

        ("Multan Relief Center", "Multan",
         "Multan, Punjab", 400000, "Online"),

        ("Rawalpindi Relief Center", "Rawalpindi",
         "Rawalpindi, Punjab", 800000, "Online")
    ]

    cursor.executemany("""
        INSERT INTO ReliefCenters
        (CenterName, Region, Address,
         StorageCapacity, NetworkStatus)
        VALUES (?, ?, ?, ?, ?)
    """, centers)

    print("ReliefCenters: 3 records inserted")

    # -----------------------------------------
    # 2. DISASTERS
    # -----------------------------------------

    disaster_types = [
        "Flood", "Earthquake", "Fire",
        "Landslide", "Heatwave", "Other"
    ]

    disasters = []

    for i in range(1, 101):

        dtype = random.choice(disaster_types)

        start = BASE_DATE - timedelta(
            days=random.randint(30, 730)
        )

        status = random.choice([
            "Active", "Resolved"
        ])

        end = (
            start + timedelta(days=random.randint(1, 30))
            if status == "Resolved"
            else None
        )

        disasters.append((
            f"{dtype} Event {i:03d}",
            dtype,
            random.randint(1, 5),
            start,
            end,
            status
        ))

    cursor.executemany("""
        INSERT INTO Disasters
        (DisasterName, DisasterType, Severity,
         StartDate, EndDate, Status)
        VALUES (?, ?, ?, ?, ?, ?)
    """, disasters)

    print("Disasters: 100 records inserted")

    cursor.execute(
        "SELECT DisasterID FROM Disasters ORDER BY DisasterID"
    )
    disaster_ids = [row[0] for row in cursor.fetchall()]

    # -----------------------------------------
    # 3. AFFECTED AREAS
    # -----------------------------------------

    districts = [
        ("Lahore", 31.5204, 74.3587),
        ("Multan", 30.1575, 71.5249),
        ("Rawalpindi", 33.5651, 73.0169),
        ("Kasur", 31.1187, 74.4637),
        ("Muzaffargarh", 30.0736, 71.1805),
        ("Rajanpur", 29.1041, 70.3297),
        ("Jhang", 31.2781, 72.3317),
        ("Sialkot", 32.4945, 74.5229),
        ("Attock", 33.7660, 72.3609),
        ("Bahawalpur", 29.3956, 71.6836)
    ]

    areas = []

    for i in range(1, 501):

        district, lat, lon = random.choice(districts)

        areas.append((
            random.choice(disaster_ids),
            f"{district} Relief Zone {i:03d}",
            district,
            random.randint(100, 50000),
            round(lat + random.uniform(-0.1, 0.1), 6),
            round(lon + random.uniform(-0.1, 0.1), 6),
            random.choice([
                "Accessible", "Restricted", "Blocked"
            ])
        ))

    cursor.executemany("""
        INSERT INTO AffectedAreas
        (DisasterID, AreaName, District,
         PopulationAffected, Latitude,
         Longitude, Accessibility)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, areas)

    print("AffectedAreas: 500 records inserted")

    # -----------------------------------------
    # 4. RESOURCE CATEGORIES
    # -----------------------------------------

    categories = [
        ("Food", "Emergency food supplies"),
        ("Water", "Drinking water supplies"),
        ("Medicine", "Medical and healthcare supplies"),
        ("Shelter", "Temporary shelter resources"),
        ("Rescue Equipment", "Search and rescue tools"),
        ("Power Equipment", "Emergency power supplies"),
        ("Fuel", "Fuel and energy supplies"),
        ("Vehicles", "Emergency transport vehicles")
    ]

    cursor.executemany("""
        INSERT INTO ResourceCategories
        (CategoryName, Description)
        VALUES (?, ?)
    """, categories)

    print("ResourceCategories: 8 records inserted")

    cursor.execute("""
        SELECT CategoryName, CategoryID
        FROM ResourceCategories
    """)

    category_ids = {
        row[0]: row[1] for row in cursor.fetchall()
    }

    # -----------------------------------------
    # 5. RESOURCES
    # -----------------------------------------

    # Five hot resources
    resources = [
        (category_ids["Power Equipment"],
         "Emergency Generator", "Unit", 0, 150000),

        (category_ids["Water"],
         "Drinking Water Bottle", "Bottle", 0, 80),

        (category_ids["Shelter"],
         "Emergency Tent", "Unit", 0, 12000),

        (category_ids["Medicine"],
         "First Aid Kit", "Kit", 1, 2500),

        (category_ids["Food"],
         "Emergency Food Pack", "Pack", 1, 1500)
    ]

    templates = {
        "Food": [
            ("Rice", "Kg"),
            ("Flour", "Kg"),
            ("Biscuits", "Pack"),
            ("Canned Food", "Can")
        ],

        "Water": [
            ("Water Container", "Unit"),
            ("Water Purification Tablet", "Pack"),
            ("Water Tank", "Unit")
        ],

        "Medicine": [
            ("Medical Kit", "Kit"),
            ("Bandage", "Pack"),
            ("Antiseptic", "Bottle"),
            ("Surgical Gloves", "Box")
        ],

        "Shelter": [
            ("Blanket", "Unit"),
            ("Sleeping Bag", "Unit"),
            ("Tarpaulin", "Sheet")
        ],

        "Rescue Equipment": [
            ("Rescue Rope", "Unit"),
            ("Safety Helmet", "Unit"),
            ("Life Jacket", "Unit")
        ],

        "Power Equipment": [
            ("Solar Panel", "Unit"),
            ("Battery", "Unit"),
            ("Portable Light", "Unit")
        ],

        "Fuel": [
            ("Diesel", "Liter"),
            ("Petrol", "Liter"),
            ("Kerosene", "Liter")
        ],

        "Vehicles": [
            ("Ambulance", "Unit"),
            ("Rescue Truck", "Unit"),
            ("Relief Van", "Unit")
        ]
    }

    cost_ranges = {
        "Food": (50, 5000),
        "Water": (50, 20000),
        "Medicine": (100, 15000),
        "Shelter": (500, 30000),
        "Rescue Equipment": (500, 50000),
        "Power Equipment": (1000, 150000),
        "Fuel": (200, 500),
        "Vehicles": (1000000, 10000000)
    }

    for i in range(6, 501):

        category = random.choice(list(templates))

        name, unit = random.choice(templates[category])

        perishable = int(
            category in ["Food", "Medicine"]
        )

        low, high = cost_ranges[category]

        resources.append((
            category_ids[category],
            f"{name} - Type {i:03d}",
            unit,
            perishable,
            round(random.uniform(low, high), 2)
        ))

    cursor.executemany("""
        INSERT INTO Resources
        (CategoryID, ResourceName, UnitOfMeasure,
         IsPerishable, UnitCost)
        VALUES (?, ?, ?, ?, ?)
    """, resources)

    print("Resources: 500 records inserted")

    # Save all changes
    conn.commit()

    print("\nFoundation data generated successfully!")
    print("Total records inserted: 1111")
    print("Random seed:", SEED)

except Exception as e:

    conn.rollback()
    print("Error:", e)
    print("Transaction rolled back.")
    raise

finally:

    cursor.close()
    conn.close()