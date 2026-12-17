USE ResQNet;
GO

SET STATISTICS IO ON;
SET STATISTICS TIME ON;

-- =============================================
-- Q2: OPTIMIZED WITHOUT ADDITIONAL INDEXES
-- =============================================

;WITH CriticalItems AS (

    SELECT
        ri.RequestItemID,
        er.CenterID,
        ri.ResourceID,
        ri.QuantityRequested

    FROM EmergencyRequests er

    JOIN RequestItems ri
        ON er.RequestID = ri.RequestID

    WHERE er.Priority >= 4
      AND er.Status IN (
          'Pending', 'PartiallyAllocated'
      )

),

ItemAllocations AS (

    SELECT
        a.RequestItemID,
        SUM(a.QuantityAllocated) AS Allocated

    FROM Allocations a

    JOIN CriticalItems ci
        ON a.RequestItemID = ci.RequestItemID

    WHERE a.Status IN (
        'Confirmed', 'Dispatched', 'Delivered'
    )

    GROUP BY a.RequestItemID

),

CriticalDemand AS (

    SELECT
        ci.CenterID,
        ci.ResourceID,

        SUM(
            ci.QuantityRequested -
            ISNULL(ia.Allocated, 0)
        ) AS OutstandingDemand

    FROM CriticalItems ci

    LEFT JOIN ItemAllocations ia
        ON ci.RequestItemID = ia.RequestItemID

    GROUP BY
        ci.CenterID,
        ci.ResourceID

),

AvailableStock AS (

    SELECT
        CenterID,
        ResourceID,

        SUM(
            QuantityAvailable - QuantityReserved
        ) AS FreeStock

    FROM Inventory

    WHERE ExpiryDate IS NULL
       OR ExpiryDate > '2026-12-09'

    GROUP BY
        CenterID,
        ResourceID

)

SELECT
    c.CenterName,
    r.ResourceName,
    s.FreeStock

FROM AvailableStock s

JOIN CriticalDemand cd
    ON s.CenterID = cd.CenterID
   AND s.ResourceID = cd.ResourceID

JOIN ReliefCenters c
    ON s.CenterID = c.CenterID

JOIN Resources r
    ON s.ResourceID = r.ResourceID

WHERE s.FreeStock < cd.OutstandingDemand

ORDER BY s.FreeStock ASC;

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;