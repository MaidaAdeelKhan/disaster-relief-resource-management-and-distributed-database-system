USE ResQNet;
GO

-- =============================================
-- QUERY 1: Verify total allocations
-- =============================================

SELECT COUNT(*) AS TotalAllocations
FROM Allocations;


-- =============================================
-- QUERY 2: Verify resource matching
-- Expected result: 0
-- =============================================

SELECT COUNT(*) AS InvalidResourceAllocations
FROM Allocations a
JOIN RequestItems ri
    ON a.RequestItemID = ri.RequestItemID
JOIN Inventory i
    ON a.InventoryID = i.InventoryID
WHERE ri.ResourceID <> i.ResourceID;


-- =============================================
-- QUERY 3: Check negative inventory
-- Expected result: 0
-- =============================================

SELECT COUNT(*) AS NegativeStockRecords
FROM Inventory
WHERE QuantityAvailable < 0
   OR QuantityReserved > QuantityAvailable;


-- =============================================
-- QUERY 4: Check over-allocation
-- Expected result: 0 rows
-- =============================================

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


-- =============================================
-- QUERY 5: Check invalid allocation dates
-- Expected result: 0
-- =============================================

SELECT COUNT(*) AS InvalidDateAllocations
FROM Allocations a
JOIN Inventory i
    ON a.InventoryID = i.InventoryID
WHERE i.ExpiryDate < CAST(a.AllocationDate AS DATE)
   OR i.ReceivedDate > CAST(a.AllocationDate AS DATE);


-- =============================================
-- QUERY 6: Local and cross-center allocations
-- =============================================

SELECT
    CASE
        WHEN er.CenterID = i.CenterID
            THEN 'Local Allocation'
        ELSE 'Cross-Center Allocation'
    END AS AllocationType,

    COUNT(*) AS TotalAllocations,
    SUM(a.QuantityAllocated) AS TotalQuantity

FROM Allocations a
JOIN RequestItems ri
    ON a.RequestItemID = ri.RequestItemID
JOIN EmergencyRequests er
    ON ri.RequestID = er.RequestID
JOIN Inventory i
    ON a.InventoryID = i.InventoryID

GROUP BY
    CASE
        WHEN er.CenterID = i.CenterID
            THEN 'Local Allocation'
        ELSE 'Cross-Center Allocation'
    END;


-- =============================================
-- QUERY 7: Request fulfillment analysis
-- =============================================

SELECT
    Status,
    COUNT(*) AS TotalRequests
FROM EmergencyRequests
GROUP BY Status
ORDER BY TotalRequests DESC;