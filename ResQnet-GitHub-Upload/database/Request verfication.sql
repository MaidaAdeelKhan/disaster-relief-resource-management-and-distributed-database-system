	--Requests
USE ResQNet;
GO

SELECT 'EmergencyRequests' AS TableName,
       COUNT(*) AS TotalRecords
FROM EmergencyRequests

UNION ALL

SELECT 'RequestItems', COUNT(*)
FROM RequestItems;

--Top 5 hot Resources 
SELECT TOP 5
    r.ResourceName,
    COUNT(*) AS RequestFrequency,
    CAST(
        COUNT(*) * 100.0 /
        (SELECT COUNT(*) FROM RequestItems)
        AS DECIMAL(10,2)
    ) AS Percentage
FROM RequestItems ri
JOIN Resources r
    ON ri.ResourceID = r.ResourceID
GROUP BY r.ResourceName
ORDER BY RequestFrequency DESC;

--Query 3 — Verify the exact 1%–40% skew
WITH ResourceFrequency AS (
    SELECT
        ResourceID,
        COUNT(*) AS Frequency
    FROM RequestItems
    GROUP BY ResourceID
),
TopResources AS (
    SELECT TOP 5 Frequency
    FROM ResourceFrequency
    ORDER BY Frequency DESC
)
SELECT
    SUM(Frequency) AS HotResourceItems,

    (SELECT COUNT(*) FROM RequestItems)
        AS TotalItems,

    CAST(
        SUM(Frequency) * 100.0 /
        (SELECT COUNT(*) FROM RequestItems)
        AS DECIMAL(10,2)
    ) AS HotKeyPercentage
FROM TopResources;


--Query 5 — Analyze emergency priorities
SELECT
    Priority,

    CASE Priority
        WHEN 5 THEN 'Critical'
        WHEN 4 THEN 'Very High'
        WHEN 3 THEN 'High'
        WHEN 2 THEN 'Medium'
        WHEN 1 THEN 'Low'
    END AS PriorityLevel,

    COUNT(*) AS TotalRequests

FROM EmergencyRequests
GROUP BY Priority
ORDER BY Priority DESC;