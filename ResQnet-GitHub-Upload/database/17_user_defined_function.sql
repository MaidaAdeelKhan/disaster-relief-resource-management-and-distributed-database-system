USE ResQNet;
GO

CREATE OR ALTER FUNCTION dbo.fn_GetUsableStock
(
    @CenterID INT,
    @ResourceID INT,
    @ReferenceDate DATE
)
RETURNS BIGINT
AS
BEGIN

    DECLARE @UsableStock BIGINT;

    SELECT @UsableStock = ISNULL(
        SUM(
            CAST(QuantityAvailable AS BIGINT)
            - QuantityReserved
        ), 0
    )
    FROM dbo.Inventory
    WHERE CenterID = @CenterID
      AND ResourceID = @ResourceID
      AND ReceivedDate <= @ReferenceDate
      AND (
          ExpiryDate IS NULL
          OR ExpiryDate >= @ReferenceDate
      );

    RETURN @UsableStock;

END;
GO

--Test function
USE ResQNet;
GO

-- =============================================
-- TEST 1: Verify function creation
-- =============================================

SELECT
    name AS FunctionName,
    type_desc AS FunctionType,
    create_date AS CreatedAt
FROM sys.objects
WHERE name = 'fn_GetUsableStock';


-- =============================================
-- TEST 2: Get generator stock in Lahore
-- =============================================

DECLARE @LahoreID INT;
DECLARE @GeneratorID INT;

SELECT @LahoreID = CenterID
FROM ReliefCenters
WHERE Region = 'Lahore';

SELECT @GeneratorID = ResourceID
FROM Resources
WHERE ResourceName = 'Emergency Generator';

SELECT
    'Lahore' AS CenterName,
    'Emergency Generator' AS ResourceName,
    dbo.fn_GetUsableStock(
        @LahoreID,
        @GeneratorID,
        '2026-12-09'
    ) AS UsableStock;


-- =============================================
-- TEST 3: Compare hot resources across centers
-- =============================================

SELECT
    c.CenterName,
    r.ResourceName,

    dbo.fn_GetUsableStock(
        c.CenterID,
        r.ResourceID,
        '2026-12-09'
    ) AS UsableStock

FROM ReliefCenters c
CROSS JOIN Resources r

WHERE r.ResourceName IN (
    'Emergency Generator',
    'Drinking Water Bottle',
    'Emergency Tent',
    'First Aid Kit',
    'Emergency Food Pack'
)

ORDER BY r.ResourceName, c.CenterName;


-- =============================================
-- TEST 4: Nonexistent resource
-- Expected result: 0
-- =============================================

SELECT dbo.fn_GetUsableStock(
    @LahoreID,
    -1,
    '2026-12-09'
) AS NonexistentResourceStock;


-- =============================================
-- TEST 5: Nonexistent center
-- Expected result: 0
-- =============================================

SELECT dbo.fn_GetUsableStock(
    -1,
    @GeneratorID,
    '2026-12-09'
) AS NonexistentCenterStock;


-- =============================================
-- TEST 6: Compare function with direct query
-- Expected result: PASS
-- =============================================

DECLARE @FunctionResult BIGINT;
DECLARE @DirectResult BIGINT;

SET @FunctionResult = dbo.fn_GetUsableStock(
    @LahoreID,
    @GeneratorID,
    '2026-12-09'
);

SELECT @DirectResult = ISNULL(
    SUM(
        CAST(QuantityAvailable AS BIGINT)
        - QuantityReserved
    ), 0
)
FROM Inventory
WHERE CenterID = @LahoreID
  AND ResourceID = @GeneratorID
  AND ReceivedDate <= '2026-12-09'
  AND (
      ExpiryDate IS NULL
      OR ExpiryDate >= '2026-12-09'
  );

SELECT
    @FunctionResult AS FunctionResult,
    @DirectResult AS DirectQueryResult,

    CASE
        WHEN @FunctionResult = @DirectResult
            THEN 'PASS'
        ELSE 'FAIL'
    END AS TestResult;


-- =============================================
-- TEST 7: Date before inventory was received
-- Expected result: 0
-- =============================================

SELECT dbo.fn_GetUsableStock(
    @LahoreID,
    @GeneratorID,
    '2000-01-01'
) AS HistoricalStock;