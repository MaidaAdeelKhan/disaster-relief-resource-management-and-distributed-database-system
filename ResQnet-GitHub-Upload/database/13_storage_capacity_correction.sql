USE ResQNet;
GO

-- Correct synthetic storage capacity

UPDATE ReliefCenters
SET StorageCapacity = 800000
WHERE Region = 'Rawalpindi';


-- Verify capacity utilization for all centers

SELECT
    c.CenterName,
    c.StorageCapacity,
    SUM(i.QuantityAvailable) AS CurrentStock,

    c.StorageCapacity - SUM(i.QuantityAvailable)
        AS RemainingCapacity,

    CAST(
        SUM(i.QuantityAvailable) * 100.0
        / c.StorageCapacity
        AS DECIMAL(10,2)
    ) AS UtilizationPercentage,

    CASE
        WHEN SUM(i.QuantityAvailable)
             > c.StorageCapacity
            THEN 'Over Capacity'
        ELSE 'Within Capacity'
    END AS CapacityStatus

FROM ReliefCenters c
JOIN Inventory i
    ON c.CenterID = i.CenterID
GROUP BY
    c.CenterName,
    c.StorageCapacity;


-- Verify that no capacity violations remain
-- Expected result: 0 rows

SELECT
    c.CenterName,
    c.StorageCapacity,
    SUM(i.QuantityAvailable) AS CurrentStock
FROM ReliefCenters c
JOIN Inventory i
    ON c.CenterID = i.CenterID
GROUP BY
    c.CenterName,
    c.StorageCapacity
HAVING SUM(i.QuantityAvailable)
       > c.StorageCapacity;