USE ResQNet;
GO

-- 1. Check all database constraints

DBCC CHECKCONSTRAINTS WITH ALL_CONSTRAINTS;


-- 2. Check database structural integrity

DBCC CHECKDB ('ResQNet') WITH NO_INFOMSGS;


-- 3. Verify exactly two items per request

SELECT
    er.RequestID,
    COUNT(ri.RequestItemID) AS TotalItems
FROM EmergencyRequests er
LEFT JOIN RequestItems ri
    ON er.RequestID = ri.RequestID
GROUP BY er.RequestID
HAVING COUNT(ri.RequestItemID) <> 2;


-- 4. Check allocation resource matching

SELECT COUNT(*) AS InvalidResourceAllocations
FROM Allocations a
JOIN RequestItems ri
    ON a.RequestItemID = ri.RequestItemID
JOIN Inventory i
    ON a.InventoryID = i.InventoryID
WHERE ri.ResourceID <> i.ResourceID;


-- 5. Check over-allocation

SELECT
    ri.RequestItemID,
    ri.QuantityRequested,
    SUM(a.QuantityAllocated) AS TotalAllocated
FROM RequestItems ri
JOIN Allocations a
    ON ri.RequestItemID = a.RequestItemID
GROUP BY
    ri.RequestItemID,
    ri.QuantityRequested
HAVING SUM(a.QuantityAllocated)
       > ri.QuantityRequested;


-- 6. Check inventory quantities

SELECT COUNT(*) AS InvalidInventory
FROM Inventory
WHERE QuantityAvailable < 0
   OR QuantityReserved < 0
   OR QuantityReserved > QuantityAvailable;


-- 7. Verify reservation consistency

;WITH ActiveReservations AS (
    SELECT
        InventoryID,
        SUM(ReservedQuantity - UsedQuantity)
            AS ExpectedReserved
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


-- 8. Check allocation chronology

SELECT COUNT(*) AS InvalidAllocationDates
FROM Allocations a
JOIN RequestItems ri
    ON a.RequestItemID = ri.RequestItemID
JOIN EmergencyRequests er
    ON ri.RequestID = er.RequestID
JOIN Inventory i
    ON a.InventoryID = i.InventoryID
WHERE a.AllocationDate < er.ReceivedAt
   OR i.ReceivedDate > CAST(a.AllocationDate AS DATE)
   OR i.ExpiryDate < CAST(a.AllocationDate AS DATE);


-- 9. Check excessive shipment quantities

SELECT
    a.AllocationID,
    a.QuantityAllocated,
    SUM(s.QuantityShipped) AS TotalShipped
FROM Shipments s
JOIN Allocations a
    ON s.AllocationID = a.AllocationID
GROUP BY
    a.AllocationID,
    a.QuantityAllocated
HAVING SUM(s.QuantityShipped)
       > a.QuantityAllocated;


-- 10. Check audit log JSON

SELECT COUNT(*) AS InvalidJSON
FROM AuditLogs
WHERE
    (OldValues IS NOT NULL
     AND ISJSON(OldValues) = 0)
OR
    (NewValues IS NOT NULL
     AND ISJSON(NewValues) = 0);


-- 11. Check disabled or untrusted foreign keys

SELECT
    name AS ForeignKeyName,
    is_disabled,
    is_not_trusted
FROM sys.foreign_keys
WHERE is_disabled = 1
   OR is_not_trusted = 1;


-- 12. Check storage capacity
-- Assuming one unit of stock uses one capacity unit

SELECT
    c.CenterName,
    c.StorageCapacity,
    SUM(i.QuantityAvailable) AS CurrentStock
FROM ReliefCenters c
JOIN Inventory i
    ON c.CenterID = i.CenterID
GROUP BY
    c.CenterName,
    c.StorageCapacity
HAVING SUM(i.QuantityAvailable)
       > c.StorageCapacity;