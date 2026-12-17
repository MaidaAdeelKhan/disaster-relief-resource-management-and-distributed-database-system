USE ResQNet;
GO

-- QUERY 1: Total audit logs

SELECT COUNT(*) AS TotalAuditLogs
FROM AuditLogs;


-- QUERY 2: Operation distribution

SELECT
    Operation,
    COUNT(*) AS TotalLogs
FROM AuditLogs
GROUP BY Operation
ORDER BY TotalLogs DESC;


-- QUERY 3: Logs by source table

SELECT
    TableName,
    COUNT(*) AS TotalLogs
FROM AuditLogs
GROUP BY TableName;


-- QUERY 4: Invalid JSON values
-- Expected result: 0

SELECT COUNT(*) AS InvalidJSONRecords
FROM AuditLogs
WHERE
    (OldValues IS NOT NULL
     AND ISJSON(OldValues) = 0)
OR
    (NewValues IS NOT NULL
     AND ISJSON(NewValues) = 0);


-- QUERY 5: Invalid source record references
-- Expected result: 0

SELECT COUNT(*) AS InvalidReferences
FROM AuditLogs l
WHERE
    (l.TableName = 'EmergencyRequests'
     AND NOT EXISTS (
        SELECT 1
        FROM EmergencyRequests er
        WHERE er.RequestID = l.RecordID
     ))
OR
    (l.TableName = 'Allocations'
     AND NOT EXISTS (
        SELECT 1
        FROM Allocations a
        WHERE a.AllocationID = l.RecordID
     ))
OR
    (l.TableName = 'Shipments'
     AND NOT EXISTS (
        SELECT 1
        FROM Shipments s
        WHERE s.ShipmentID = l.RecordID
     ))
OR
    (l.TableName = 'Reservations'
     AND NOT EXISTS (
        SELECT 1
        FROM Reservations r
        WHERE r.ReservationID = l.RecordID
     ));


-- QUERY 6: Audit logs by relief center

SELECT
    c.CenterName,
    COUNT(*) AS TotalLogs
FROM AuditLogs l
JOIN ReliefCenters c
    ON l.CenterID = c.CenterID
GROUP BY c.CenterName;


-- QUERY 7: Extract values from JSON

SELECT TOP 10
    LogID,
    Operation,
    JSON_VALUE(
        NewValues, '$.AllocationID'
    ) AS AllocationID,
    JSON_VALUE(
        NewValues, '$.QuantityAllocated'
    ) AS AllocatedQuantity,
    LogDate
FROM AuditLogs
WHERE Operation = 'ALLOCATE'
ORDER BY LogID;


-- QUERY 8: Recent audit records

SELECT TOP 10 *
FROM AuditLogs
ORDER BY LogDate DESC, LogID DESC;