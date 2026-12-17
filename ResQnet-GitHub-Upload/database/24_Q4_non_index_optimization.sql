USE ResQNet;
GO

SET STATISTICS IO ON;
SET STATISTICS TIME ON;

-- =============================================
-- Q4: NON-INDEX OPTIMIZATION
-- Early TOP selection and projection pushdown
-- =============================================

;WITH TopOverdueRequests AS (

    SELECT TOP 10
        RequestID,
        CenterID,
        AreaID,
        Priority,
        RequestDate,
        RequiredBy,
        Status,

        DATEDIFF(
            HOUR,
            RequiredBy,
            '2026-12-09'
        ) AS HoursOverdue

    FROM EmergencyRequests

    WHERE RequiredBy < '2026-12-09'
      AND Status NOT IN (
          'Completed', 'Cancelled'
      )

    ORDER BY
        Priority DESC,
        HoursOverdue DESC,
        RequestID

)

SELECT
    er.RequestID,
    c.CenterName,
    ar.AreaName,
    d.DisasterType,
    er.Priority,
    er.RequestDate,
    er.RequiredBy,
    er.Status,
    er.HoursOverdue

FROM TopOverdueRequests er

JOIN ReliefCenters c
    ON er.CenterID = c.CenterID

JOIN AffectedAreas ar
    ON er.AreaID = ar.AreaID

JOIN Disasters d
    ON ar.DisasterID = d.DisasterID

ORDER BY
    er.Priority DESC,
    er.HoursOverdue DESC,
    er.RequestID;

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;