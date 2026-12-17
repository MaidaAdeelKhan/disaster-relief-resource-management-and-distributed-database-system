USE ResQNet;
GO

SET STATISTICS IO ON;
SET STATISTICS TIME ON;

-- =============================================
-- Q1: NON-INDEX OPTIMIZATION
-- Early aggregation and numeric grouping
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

),

DemandSummary AS (

    SELECT
        er.CenterID,
        ri.ResourceID,

        SUM(ri.QuantityRequested) AS TotalDemand,

        SUM(
            ISNULL(ia.AllocatedQuantity, 0)
        ) AS TotalAllocated

    FROM EmergencyRequests er

    JOIN RequestItems ri
        ON er.RequestID = ri.RequestID

    LEFT JOIN ItemAllocations ia
        ON ri.RequestItemID = ia.RequestItemID

    WHERE er.Status <> 'Cancelled'

    GROUP BY
        er.CenterID,
        ri.ResourceID

)

SELECT
    c.CenterName,
    r.ResourceName,

    ds.TotalDemand,
    ds.TotalAllocated,

    ds.TotalDemand - ds.TotalAllocated
        AS UnfulfilledDemand,

    CAST(
        ds.TotalAllocated * 100.0
        / NULLIF(ds.TotalDemand, 0)
        AS DECIMAL(10,2)
    ) AS FulfillmentPercentage,

    CASE
        WHEN ds.TotalAllocated = ds.TotalDemand
            THEN 'Fully Fulfilled'

        WHEN ds.TotalAllocated = 0
            THEN 'Unfulfilled'

        ELSE 'Partially Fulfilled'
    END AS FulfillmentStatus

FROM DemandSummary ds

JOIN ReliefCenters c
    ON ds.CenterID = c.CenterID

JOIN Resources r
    ON ds.ResourceID = r.ResourceID

ORDER BY UnfulfilledDemand DESC;

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;