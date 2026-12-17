USE ResQNet;
GO

SET STATISTICS IO ON;
SET STATISTICS TIME ON;
-- =============================================
-- Q1: EMERGENCY DEMAND FULFILLMENT
-- =============================================

;WITH ItemAllocations AS (
    SELECT
        RequestItemID,
        SUM(QuantityAllocated) AS AllocatedQuantity
    FROM Allocations
    WHERE Status IN (
        'Confirmed', 'Dispatched', 'Delivered'
    )
    GROUP BY RequestItemID
)
SELECT
    c.CenterName,
    r.ResourceName,

    SUM(ri.QuantityRequested) AS TotalDemand,

    SUM(ISNULL(ia.AllocatedQuantity, 0))
        AS TotalAllocated,

    SUM(
        ri.QuantityRequested -
        ISNULL(ia.AllocatedQuantity, 0)
    ) AS UnfulfilledDemand,

    CAST(
        SUM(ISNULL(ia.AllocatedQuantity, 0))
        * 100.0 /
        NULLIF(SUM(ri.QuantityRequested), 0)
        AS DECIMAL(10,2)
    ) AS FulfillmentPercentage,

    CASE
        WHEN SUM(ISNULL(ia.AllocatedQuantity, 0))
             = SUM(ri.QuantityRequested)
            THEN 'Fully Fulfilled'

        WHEN SUM(ISNULL(ia.AllocatedQuantity, 0))
             = 0
            THEN 'Unfulfilled'

        ELSE 'Partially Fulfilled'
    END AS FulfillmentStatus

FROM EmergencyRequests er

JOIN ReliefCenters c
    ON er.CenterID = c.CenterID

JOIN RequestItems ri
    ON er.RequestID = ri.RequestID

JOIN Resources r
    ON ri.ResourceID = r.ResourceID

LEFT JOIN ItemAllocations ia
    ON ri.RequestItemID = ia.RequestItemID

WHERE er.Status <> 'Cancelled'

GROUP BY
    c.CenterName,
    r.ResourceName

ORDER BY UnfulfilledDemand DESC;


-- =============================================
-- Q2: CRITICAL RESOURCE SHORTAGES
-- Correlated subquery
-- =============================================

SELECT
    c.CenterName,
    r.ResourceName,

    SUM(
        i.QuantityAvailable - i.QuantityReserved
    ) AS FreeStock

FROM Inventory i

JOIN ReliefCenters c
    ON i.CenterID = c.CenterID

JOIN Resources r
    ON i.ResourceID = r.ResourceID

WHERE i.ExpiryDate IS NULL
   OR i.ExpiryDate > '2026-12-09'

GROUP BY
    i.CenterID,
    i.ResourceID,
    c.CenterName,
    r.ResourceName

HAVING SUM(
    i.QuantityAvailable - i.QuantityReserved
) < (
    SELECT ISNULL(SUM(
        ri.QuantityRequested -
        ISNULL(aa.Allocated, 0)
    ), 0)

    FROM RequestItems ri

    JOIN EmergencyRequests er
        ON ri.RequestID = er.RequestID

    OUTER APPLY (
        SELECT SUM(a.QuantityAllocated)
            AS Allocated
        FROM Allocations a
        WHERE a.RequestItemID = ri.RequestItemID
        AND a.Status IN (
            'Confirmed', 'Dispatched', 'Delivered'
        )
    ) aa

    WHERE ri.ResourceID = i.ResourceID
      AND er.CenterID = i.CenterID
      AND er.Priority >= 4
      AND er.Status IN (
          'Pending', 'PartiallyAllocated'
      )
)

ORDER BY FreeStock ASC;


-- =============================================
-- Q3: ABOVE-AVERAGE REGIONAL DEMAND
-- Non-correlated subquery
-- =============================================

SELECT
    c.CenterName,
    COUNT(*) AS TotalRequests

FROM EmergencyRequests er

JOIN ReliefCenters c
    ON er.CenterID = c.CenterID

GROUP BY c.CenterName

HAVING COUNT(*) > (
    SELECT AVG(
        CAST(RequestCount AS DECIMAL(18,2))
    )
    FROM (
        SELECT
            CenterID,
            COUNT(*) AS RequestCount
        FROM EmergencyRequests
        GROUP BY CenterID
    ) AS RegionalDemand
)

ORDER BY TotalRequests DESC;


-- =============================================
-- Q4: TOP 10 OVERDUE EMERGENCY REQUESTS
-- =============================================

SELECT TOP 10
    er.RequestID,
    c.CenterName,
    ar.AreaName,
    d.DisasterType,
    er.Priority,
    er.RequestDate,
    er.RequiredBy,
    er.Status,

    DATEDIFF(
        HOUR,
        er.RequiredBy,
        '2026-12-09'
    ) AS HoursOverdue

FROM EmergencyRequests er

JOIN ReliefCenters c
    ON er.CenterID = c.CenterID

JOIN AffectedAreas ar
    ON er.AreaID = ar.AreaID

JOIN Disasters d
    ON ar.DisasterID = d.DisasterID

WHERE er.RequiredBy < '2026-12-09'
  AND er.Status NOT IN (
      'Completed', 'Cancelled'
  )

ORDER BY
    er.Priority DESC,
    HoursOverdue DESC,
    er.RequestID;


-- =============================================
-- Q5: SHIPMENT PERFORMANCE BY CENTER
-- Date-range query
-- =============================================

SELECT
    c.CenterName,

    COUNT(*) AS DeliveredShipments,

    SUM(
        CASE
            WHEN s.ActualDelivery <= s.ExpectedDelivery
                THEN 1
            ELSE 0
        END
    ) AS OnTimeDeliveries,

    SUM(
        CASE
            WHEN s.ActualDelivery > s.ExpectedDelivery
                THEN 1
            ELSE 0
        END
    ) AS LateDeliveries,

    CAST(
        AVG(
            CAST(
                DATEDIFF(
                    MINUTE,
                    s.DispatchDate,
                    s.ActualDelivery
                ) AS DECIMAL(18,2)
            )
        ) / 60.0
        AS DECIMAL(10,2)
    ) AS AverageDeliveryHours,

    CAST(
        SUM(
            CASE
                WHEN s.ActualDelivery <= s.ExpectedDelivery
                    THEN 1
                ELSE 0
            END
        ) * 100.0 / COUNT(*)
        AS DECIMAL(10,2)
    ) AS OnTimePercentage

FROM Shipments s

JOIN Allocations a
    ON s.AllocationID = a.AllocationID

JOIN Inventory i
    ON a.InventoryID = i.InventoryID

JOIN ReliefCenters c
    ON i.CenterID = c.CenterID

WHERE s.Status = 'Delivered'
  AND s.ActualDelivery >= '2026-12-05'
  AND s.ActualDelivery < '2026-12-10'

GROUP BY c.CenterName

ORDER BY OnTimePercentage DESC;

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;