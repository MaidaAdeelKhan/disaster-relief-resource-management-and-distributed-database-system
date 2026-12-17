USE ResQNet;
GO

-- QUERY 1: Total shipments

SELECT COUNT(*) AS TotalShipments
FROM Shipments;


-- QUERY 2: Shipment status distribution

SELECT
    Status,
    COUNT(*) AS TotalShipments
FROM Shipments
GROUP BY Status;


-- QUERY 3: Check excessive shipment quantities
-- Expected result: 0 rows

SELECT
    a.AllocationID,
    a.QuantityAllocated,
    SUM(s.QuantityShipped) AS TotalShipped
FROM Shipments s
JOIN Allocations a
    ON s.AllocationID = a.AllocationID
GROUP BY
    a.AllocationID,
    a.QuantityAllocated
HAVING SUM(s.QuantityShipped)
       > a.QuantityAllocated;


-- QUERY 4: Verify shipment dates
-- Expected result: 0

SELECT COUNT(*) AS InvalidShipmentDates
FROM Shipments s
JOIN Allocations a
    ON s.AllocationID = a.AllocationID
WHERE s.DispatchDate < a.AllocationDate
   OR s.ActualDelivery < s.DispatchDate
   OR s.ExpectedDelivery < s.DispatchDate;


-- QUERY 5: Delivered shipments without delivery dates
-- Expected result: 0

SELECT COUNT(*) AS InvalidDeliveredShipments
FROM Shipments
WHERE Status = 'Delivered'
AND ActualDelivery IS NULL;


-- QUERY 6: Check duplicate tracking numbers
-- Expected result: 0 rows

SELECT
    TrackingNumber,
    COUNT(*) AS DuplicateCount
FROM Shipments
GROUP BY TrackingNumber
HAVING COUNT(*) > 1;


-- QUERY 7: Updated allocation statuses

SELECT
    Status,
    COUNT(*) AS TotalAllocations
FROM Allocations
GROUP BY Status;


-- QUERY 8: Updated emergency request statuses

SELECT
    Status,
    COUNT(*) AS TotalRequests
FROM EmergencyRequests
GROUP BY Status;


-- QUERY 9: On-time vs late deliveries

SELECT
    CASE
        WHEN ActualDelivery <= ExpectedDelivery
            THEN 'On-Time Delivery'
        ELSE 'Late Delivery'
    END AS DeliveryPerformance,
    COUNT(*) AS TotalShipments
FROM Shipments
WHERE Status = 'Delivered'
GROUP BY
    CASE
        WHEN ActualDelivery <= ExpectedDelivery
            THEN 'On-Time Delivery'
        ELSE 'Late Delivery'
    END;