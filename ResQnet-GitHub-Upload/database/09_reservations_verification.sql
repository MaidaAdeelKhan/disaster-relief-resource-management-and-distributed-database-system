USE ResQNet;
GO

-- QUERY 1: Total reservations

SELECT COUNT(*) AS TotalReservations
FROM Reservations;


-- QUERY 2: Reservation status distribution

SELECT
    Status,
    COUNT(*) AS TotalReservations,
    SUM(ReservedQuantity) AS TotalQuantity
FROM Reservations
GROUP BY Status;


-- QUERY 3: Check invalid inventory reservations
-- Expected result: 0

SELECT COUNT(*) AS InvalidInventoryRecords
FROM Inventory
WHERE QuantityReserved > QuantityAvailable
   OR QuantityReserved < 0;


-- QUERY 4: Check invalid reservation quantities
-- Expected result: 0

SELECT COUNT(*) AS InvalidReservations
FROM Reservations
WHERE UsedQuantity > ReservedQuantity
   OR UsedQuantity < 0
   OR ReservedQuantity <= 0;


-- QUERY 5: Check invalid reservation dates
-- Expected result: 0

SELECT COUNT(*) AS InvalidReservationDates
FROM Reservations
WHERE ExpiresAt <= ReservedAt;


-- QUERY 6: Verify inventory-reservation consistency
-- Expected result: 0 rows

WITH ActiveReservations AS (
    SELECT
        InventoryID,
        SUM(
            ReservedQuantity - UsedQuantity
        ) AS ExpectedReserved
    FROM Reservations
    WHERE Status = 'Active'
    GROUP BY InventoryID
)
SELECT
    i.InventoryID,
    i.QuantityReserved,
    ISNULL(ar.ExpectedReserved, 0)
        AS ExpectedReserved
FROM Inventory i
LEFT JOIN ActiveReservations ar
    ON i.InventoryID = ar.InventoryID
WHERE i.QuantityReserved <>
      ISNULL(ar.ExpectedReserved, 0);


-- QUERY 7: Local vs cross-center reservations

SELECT
    CASE
        WHEN r.CenterID = i.CenterID
            THEN 'Local Reservation'
        ELSE 'Cross-Center Reservation'
    END AS ReservationType,

    COUNT(*) AS TotalReservations,

    SUM(
        r.ReservedQuantity - r.UsedQuantity
    ) AS ReservedQuantity

FROM Reservations r
JOIN Inventory i
    ON r.InventoryID = i.InventoryID
WHERE r.Status = 'Active'
GROUP BY
    CASE
        WHEN r.CenterID = i.CenterID
            THEN 'Local Reservation'
        ELSE 'Cross-Center Reservation'
    END;


-- QUERY 8: Available and reserved stock by center

SELECT
    c.CenterName,
    SUM(i.QuantityAvailable) AS TotalStock,
    SUM(i.QuantityReserved) AS ReservedStock,

    SUM(
        i.QuantityAvailable - i.QuantityReserved
    ) AS FreeStock

FROM Inventory i
JOIN ReliefCenters c
    ON i.CenterID = c.CenterID
GROUP BY c.CenterName;


-- QUERY 9: Verify reservation status against dates
-- Expected result: 0

DECLARE @ReferenceDate DATETIME2 = '2026-12-09';

SELECT COUNT(*) AS InvalidReservationStatus
FROM Reservations
WHERE
    (Status = 'Active'
     AND ExpiresAt <= @ReferenceDate)
OR
    (Status = 'Expired'
     AND ExpiresAt > @ReferenceDate);