USE ResQNet;
GO

SET STATISTICS IO ON;
SET STATISTICS TIME ON;

-- =============================================
-- Q3: NON-INDEX OPTIMIZATION
-- Window function instead of repeated aggregation
-- =============================================

;WITH RegionalDemand AS (

    SELECT
        CenterID,
        COUNT(*) AS TotalRequests

    FROM EmergencyRequests

    GROUP BY CenterID

),

DemandWithAverage AS (

    SELECT
        CenterID,
        TotalRequests,

        AVG(
            CAST(TotalRequests AS DECIMAL(18,2))
        ) OVER () AS AverageRequests

    FROM RegionalDemand

)

SELECT
    c.CenterName,
    d.TotalRequests

FROM DemandWithAverage d

JOIN ReliefCenters c
    ON d.CenterID = c.CenterID

WHERE d.TotalRequests > d.AverageRequests

ORDER BY d.TotalRequests DESC;

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;