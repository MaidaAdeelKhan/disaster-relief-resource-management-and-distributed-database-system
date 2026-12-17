USE ResQNet;
GO

WITH TableCounts AS (

    SELECT 'ReliefCenters' AS TableName,
           COUNT_BIG(*) AS TotalRecords
    FROM ReliefCenters

    UNION ALL
    SELECT 'Disasters', COUNT_BIG(*)
    FROM Disasters

    UNION ALL
    SELECT 'AffectedAreas', COUNT_BIG(*)
    FROM AffectedAreas

    UNION ALL
    SELECT 'ResourceCategories', COUNT_BIG(*)
    FROM ResourceCategories

    UNION ALL
    SELECT 'Resources', COUNT_BIG(*)
    FROM Resources

    UNION ALL
    SELECT 'Inventory', COUNT_BIG(*)
    FROM Inventory

    UNION ALL
    SELECT 'EmergencyRequests', COUNT_BIG(*)
    FROM EmergencyRequests

    UNION ALL
    SELECT 'RequestItems', COUNT_BIG(*)
    FROM RequestItems

    UNION ALL
    SELECT 'Allocations', COUNT_BIG(*)
    FROM Allocations

    UNION ALL
    SELECT 'Shipments', COUNT_BIG(*)
    FROM Shipments

    UNION ALL
    SELECT 'Reservations', COUNT_BIG(*)
    FROM Reservations

    UNION ALL
    SELECT 'AuditLogs', COUNT_BIG(*)
    FROM AuditLogs
)

SELECT
    TableName,
    TotalRecords
FROM TableCounts

UNION ALL

SELECT
    'GRAND TOTAL',
    SUM(TotalRecords)
FROM TableCounts;