USE ResQNet;
GO

SET STATISTICS IO ON;
SET STATISTICS TIME ON;

-- =============================================
-- Q5: NON-INDEX OPTIMIZATION
-- Early aggregation before descriptive joins
-- =============================================

;WITH ShipmentSummary AS (

    SELECT
        a.InventoryID,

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

        SUM(
            CAST(
                DATEDIFF(
                    MINUTE,
                    s.DispatchDate,
                    s.ActualDelivery
                ) AS DECIMAL(18,2)
            )
        ) AS TotalDeliveryMinutes

    FROM Shipments s

    JOIN Allocations a
        ON s.AllocationID = a.AllocationID

    WHERE s.Status = 'Delivered'
      AND s.ActualDelivery >= '2026-12-05'
      AND s.ActualDelivery < '2026-12-10'

    GROUP BY a.InventoryID

)

SELECT
    c.CenterName,

    SUM(ss.DeliveredShipments)
        AS DeliveredShipments,

    SUM(ss.OnTimeDeliveries)
        AS OnTimeDeliveries,

    SUM(ss.LateDeliveries)
        AS LateDeliveries,

    CAST(
        SUM(ss.TotalDeliveryMinutes)
        / NULLIF(SUM(ss.DeliveredShipments), 0)
        / 60.0
        AS DECIMAL(10,2)
    ) AS AverageDeliveryHours,

    CAST(
        SUM(ss.OnTimeDeliveries) * 100.0
        / NULLIF(SUM(ss.DeliveredShipments), 0)
        AS DECIMAL(10,2)
    ) AS OnTimePercentage

FROM ShipmentSummary ss

JOIN Inventory i
    ON ss.InventoryID = i.InventoryID

JOIN ReliefCenters c
    ON i.CenterID = c.CenterID

GROUP BY c.CenterName

ORDER BY OnTimePercentage DESC;

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;