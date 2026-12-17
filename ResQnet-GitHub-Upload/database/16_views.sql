USE ResQNet;
GO

-- =============================================
-- VIEW 1: INVENTORY AVAILABILITY
-- =============================================

CREATE OR ALTER VIEW dbo.vw_InventoryAvailability
AS

SELECT
    c.CenterID,
    c.CenterName,
    c.Region,
    r.ResourceID,
    r.ResourceName,
    rc.CategoryName,
    r.UnitOfMeasure,

    COUNT(*) AS TotalBatches,

    SUM(i.QuantityAvailable) AS TotalStock,

    SUM(i.QuantityReserved) AS ReservedStock,

    SUM(
        i.QuantityAvailable - i.QuantityReserved
    ) AS FreeStock,

    SUM(
        CASE
            WHEN i.ExpiryDate < CAST(GETDATE() AS DATE)
                THEN i.QuantityAvailable
            ELSE 0
        END
    ) AS ExpiredStock,

    SUM(
        CASE
            WHEN i.ExpiryDate IS NULL
              OR i.ExpiryDate >= CAST(GETDATE() AS DATE)
            THEN i.QuantityAvailable - i.QuantityReserved
            ELSE 0
        END
    ) AS UsableFreeStock,

    CASE
        WHEN SUM(
            CASE
                WHEN i.ExpiryDate IS NULL
                  OR i.ExpiryDate >= CAST(GETDATE() AS DATE)
                THEN i.QuantityAvailable - i.QuantityReserved
                ELSE 0
            END
        ) = 0
            THEN 'Out of Stock'

        WHEN SUM(
            CASE
                WHEN i.ExpiryDate IS NULL
                  OR i.ExpiryDate >= CAST(GETDATE() AS DATE)
                THEN i.QuantityAvailable - i.QuantityReserved
                ELSE 0
            END
        ) <= 10
            THEN 'Low Stock'

        ELSE 'Available'
    END AS StockStatus

FROM Inventory i

JOIN ReliefCenters c
    ON i.CenterID = c.CenterID

JOIN Resources r
    ON i.ResourceID = r.ResourceID

JOIN ResourceCategories rc
    ON r.CategoryID = rc.CategoryID

GROUP BY
    c.CenterID,
    c.CenterName,
    c.Region,
    r.ResourceID,
    r.ResourceName,
    rc.CategoryName,
    r.UnitOfMeasure;

GO


-- =============================================
-- VIEW 2: EMERGENCY REQUEST FULFILLMENT
-- =============================================

CREATE OR ALTER VIEW dbo.vw_RequestFulfillment
AS

WITH ItemAllocations AS (

    SELECT
        RequestItemID,

        SUM(
            CASE
                WHEN Status IN (
                    'Confirmed',
                    'Dispatched',
                    'Delivered'
                )
                THEN QuantityAllocated
                ELSE 0
            END
        ) AS AllocatedQuantity,

        SUM(
            CASE
                WHEN Status = 'Delivered'
                THEN QuantityAllocated
                ELSE 0
            END
        ) AS DeliveredQuantity

    FROM Allocations
    GROUP BY RequestItemID

),

RequestSummary AS (

    SELECT
        ri.RequestID,

        COUNT(*) AS TotalItems,

        SUM(
            CASE
                WHEN ISNULL(ia.AllocatedQuantity, 0)
                     >= ri.QuantityRequested
                THEN 1
                ELSE 0
            END
        ) AS FullyAllocatedItems,

        SUM(
            CASE
                WHEN ISNULL(ia.DeliveredQuantity, 0)
                     >= ri.QuantityRequested
                THEN 1
                ELSE 0
            END
        ) AS FullyDeliveredItems,

        AVG(
            CAST(
                ISNULL(ia.AllocatedQuantity, 0)
                * 100.0 / ri.QuantityRequested
                AS DECIMAL(18,4)
            )
        ) AS FulfillmentPercentage

    FROM RequestItems ri

    LEFT JOIN ItemAllocations ia
        ON ri.RequestItemID = ia.RequestItemID

    GROUP BY ri.RequestID

)

SELECT
    er.RequestID,
    er.RequestKey,
    c.CenterName,
    ar.AreaName,
    ar.District,
    d.DisasterType,
    er.Priority,
    er.RequestDate,
    er.ReceivedAt,
    er.RequiredBy,
    er.Status,

    ISNULL(rs.TotalItems, 0) AS TotalItems,

    ISNULL(rs.FullyAllocatedItems, 0)
        AS FullyAllocatedItems,

    ISNULL(rs.FullyDeliveredItems, 0)
        AS FullyDeliveredItems,

    CAST(
        ISNULL(rs.FulfillmentPercentage, 0)
        AS DECIMAL(10,2)
    ) AS FulfillmentPercentage,

    CASE
        WHEN er.Status = 'Cancelled'
            THEN 'Cancelled'

        WHEN er.Status = 'Completed'
            THEN 'Completed'

        WHEN er.RequiredBy < GETDATE()
            THEN 'Overdue'

        ELSE 'Within Deadline'
    END AS DeadlineStatus

FROM EmergencyRequests er

JOIN ReliefCenters c
    ON er.CenterID = c.CenterID

JOIN AffectedAreas ar
    ON er.AreaID = ar.AreaID

JOIN Disasters d
    ON ar.DisasterID = d.DisasterID

LEFT JOIN RequestSummary rs
    ON er.RequestID = rs.RequestID;

GO

--Test views
USE ResQNet;
GO

-- TEST 1: Verify that both views exist

SELECT
    name AS ViewName,
    create_date AS CreatedAt
FROM sys.views
WHERE name IN (
    'vw_InventoryAvailability',
    'vw_RequestFulfillment'
);


-- TEST 2: Count records in both views

SELECT
    'InventoryAvailability' AS ViewName,
    COUNT(*) AS TotalRecords
FROM dbo.vw_InventoryAvailability

UNION ALL

SELECT
    'RequestFulfillment',
    COUNT(*)
FROM dbo.vw_RequestFulfillment;


-- TEST 3: Display inventory availability

SELECT TOP 20 *
FROM dbo.vw_InventoryAvailability
ORDER BY CenterID, ResourceID;


-- TEST 4: Monitor five hot resources

SELECT
    CenterName,
    ResourceName,
    TotalStock,
    ReservedStock,
    UsableFreeStock,
    StockStatus
FROM dbo.vw_InventoryAvailability
WHERE ResourceName IN (
    'Emergency Generator',
    'Drinking Water Bottle',
    'Emergency Tent',
    'First Aid Kit',
    'Emergency Food Pack'
)
ORDER BY ResourceName, CenterName;


-- TEST 5: Identify stock shortages

SELECT TOP 20
    CenterName,
    ResourceName,
    UsableFreeStock,
    StockStatus
FROM dbo.vw_InventoryAvailability
WHERE StockStatus IN (
    'Low Stock', 'Out of Stock'
)
ORDER BY UsableFreeStock;


-- TEST 6: Display request fulfillment

SELECT TOP 20 *
FROM dbo.vw_RequestFulfillment
ORDER BY RequestID;


-- TEST 7: Critical overdue requests

SELECT TOP 10
    RequestID,
    CenterName,
    District,
    Priority,
    FulfillmentPercentage,
    DeadlineStatus
FROM dbo.vw_RequestFulfillment
WHERE Priority = 5
  AND DeadlineStatus = 'Overdue'
ORDER BY FulfillmentPercentage, RequestID;


-- TEST 8: Regional fulfillment summary

SELECT
    CenterName,
    COUNT(*) AS TotalRequests,

    CAST(
        AVG(FulfillmentPercentage)
        AS DECIMAL(10,2)
    ) AS AverageFulfillment,

    SUM(
        CASE
            WHEN DeadlineStatus = 'Overdue'
            THEN 1
            ELSE 0
        END
    ) AS OverdueRequests

FROM dbo.vw_RequestFulfillment
WHERE Status <> 'Cancelled'
GROUP BY CenterName;


-- TEST 9: Check inventory view consistency
-- Expected result: 0

SELECT COUNT(*) AS InvalidStockRecords
FROM dbo.vw_InventoryAvailability
WHERE FreeStock < 0
   OR UsableFreeStock < 0
   OR UsableFreeStock > FreeStock;


-- TEST 10: Check fulfillment percentage
-- Expected result: 0

SELECT COUNT(*) AS InvalidFulfillmentRecords
FROM dbo.vw_RequestFulfillment
WHERE FulfillmentPercentage < 0
   OR FulfillmentPercentage > 100;