USE ResQNet;
GO

SET NOCOUNT ON;

-- =============================================
-- PREPARATION: SELECT VALID TEST RECORDS
-- =============================================

DECLARE @RequestItemID INT;
DECLARE @InventoryID INT;
DECLARE @CenterID INT;
DECLARE @WrongInventoryID INT;
DECLARE @BeforeStock INT;
DECLARE @BeforeReserved INT;
DECLARE @BeforeLogs BIGINT;
DECLARE @BeforeAllocations BIGINT;
DECLARE @BeforeReservations BIGINT;
DECLARE @Now DATETIME2 = SYSUTCDATETIME();

SELECT TOP 1
    @RequestItemID = ri.RequestItemID,
    @InventoryID = i.InventoryID,
    @CenterID = i.CenterID

FROM RequestItems ri

JOIN EmergencyRequests er
    ON ri.RequestID = er.RequestID

JOIN Inventory i
    ON ri.ResourceID = i.ResourceID

OUTER APPLY (
    SELECT SUM(a.QuantityAllocated) AS Allocated
    FROM Allocations a
    WHERE a.RequestItemID = ri.RequestItemID
      AND a.Status IN (
          'Confirmed', 'Dispatched', 'Delivered'
      )
) aa

WHERE er.Status IN (
    'Pending', 'PartiallyAllocated'
)
AND er.ReceivedAt <= @Now
AND ri.QuantityRequested > ISNULL(aa.Allocated, 0)
AND i.QuantityAvailable - i.QuantityReserved >= 2
AND i.ExpiryDate IS NULL
AND i.ReceivedDate <= CAST(@Now AS DATE)

ORDER BY ri.RequestItemID, i.InventoryID;

IF @RequestItemID IS NULL
    THROW 50300, 'No suitable test records found.', 1;

SELECT TOP 1
    @WrongInventoryID = i.InventoryID
FROM Inventory i
WHERE i.ResourceID <> (
    SELECT ResourceID
    FROM RequestItems
    WHERE RequestItemID = @RequestItemID
)
ORDER BY i.InventoryID;

SELECT
    @BeforeStock = QuantityAvailable,
    @BeforeReserved = QuantityReserved
FROM Inventory
WHERE InventoryID = @InventoryID;

SELECT @BeforeLogs = COUNT_BIG(*)
FROM AuditLogs;

SELECT @BeforeAllocations = COUNT_BIG(*)
FROM Allocations;

SELECT @BeforeReservations = COUNT_BIG(*)
FROM Reservations;

SELECT
    @RequestItemID AS TestRequestItemID,
    @InventoryID AS TestInventoryID,
    @CenterID AS TestCenterID,
    @BeforeStock AS InitialStock,
    @BeforeReserved AS InitialReservedStock;


-- =============================================
-- T1: SUCCESSFUL RESOURCE ALLOCATION
-- =============================================

BEGIN TRY

    BEGIN TRANSACTION;

    EXEC dbo.usp_AllocateResource
        @RequestItemID = @RequestItemID,
        @InventoryID = @InventoryID,
        @Quantity = 1;

    SELECT
        'T1: Valid allocation' AS TestCase,
        @BeforeStock AS StockBefore,
        QuantityAvailable AS StockAfter,

        CASE
            WHEN QuantityAvailable = @BeforeStock - 1
            AND (SELECT COUNT_BIG(*) FROM Allocations)
                = @BeforeAllocations + 1
            THEN 'PASS'
            ELSE 'FAIL'
        END AS TestResult

    FROM Inventory
    WHERE InventoryID = @InventoryID;

    ROLLBACK TRANSACTION;

END TRY
BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    SELECT
        'T1: Valid allocation' AS TestCase,
        'FAIL' AS TestResult,
        ERROR_MESSAGE() AS ErrorMessage;

END CATCH;


-- =============================================
-- T2: ALLOCATION EXCEEDING FREE STOCK
-- =============================================

DECLARE @ExcessQuantity INT =
    @BeforeStock - @BeforeReserved + 1;

BEGIN TRY

    BEGIN TRANSACTION;

    EXEC dbo.usp_AllocateResource
        @RequestItemID = @RequestItemID,
        @InventoryID = @InventoryID,
        @Quantity = @ExcessQuantity;

    SELECT
        'T2: Excess allocation' AS TestCase,
        'FAIL' AS TestResult;

    ROLLBACK TRANSACTION;

END TRY
BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    SELECT
        'T2: Excess allocation' AS TestCase,
        CASE WHEN ERROR_NUMBER() = 50009
            THEN 'PASS' ELSE 'FAIL'
        END AS TestResult,
        ERROR_NUMBER() AS ErrorNumber,
        ERROR_MESSAGE() AS ErrorMessage;

END CATCH;


-- =============================================
-- T3: INVALID ZERO QUANTITY
-- =============================================

BEGIN TRY

    BEGIN TRANSACTION;

    EXEC dbo.usp_AllocateResource
        @RequestItemID = @RequestItemID,
        @InventoryID = @InventoryID,
        @Quantity = 0;

    SELECT
        'T3: Zero quantity' AS TestCase,
        'FAIL' AS TestResult;

    ROLLBACK TRANSACTION;

END TRY
BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    SELECT
        'T3: Zero quantity' AS TestCase,
        CASE WHEN ERROR_NUMBER() = 50001
            THEN 'PASS' ELSE 'FAIL'
        END AS TestResult,
        ERROR_MESSAGE() AS ErrorMessage;

END CATCH;


-- =============================================
-- T4: SUCCESSFUL RESERVATION
-- =============================================

BEGIN TRY

    BEGIN TRANSACTION;

    EXEC dbo.usp_CreateReservation
        @InventoryID = @InventoryID,
        @CenterID = @CenterID,
        @Quantity = 1,
        @DurationHours = 24;

    SELECT
        'T4: Valid reservation' AS TestCase,
        @BeforeReserved AS ReservedBefore,
        QuantityReserved AS ReservedAfter,

        CASE
            WHEN QuantityReserved = @BeforeReserved + 1
            AND QuantityAvailable = @BeforeStock
            AND (SELECT COUNT_BIG(*) FROM Reservations)
                = @BeforeReservations + 1
            THEN 'PASS'
            ELSE 'FAIL'
        END AS TestResult

    FROM Inventory
    WHERE InventoryID = @InventoryID;

    ROLLBACK TRANSACTION;

END TRY
BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    SELECT
        'T4: Valid reservation' AS TestCase,
        'FAIL' AS TestResult,
        ERROR_MESSAGE() AS ErrorMessage;

END CATCH;


-- =============================================
-- T5: RESERVATION EXCEEDING FREE STOCK
-- =============================================

BEGIN TRY

    BEGIN TRANSACTION;

    EXEC dbo.usp_CreateReservation
        @InventoryID = @InventoryID,
        @CenterID = @CenterID,
        @Quantity = @ExcessQuantity,
        @DurationHours = 24;

    SELECT
        'T5: Excess reservation' AS TestCase,
        'FAIL' AS TestResult;

    ROLLBACK TRANSACTION;

END TRY
BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    SELECT
        'T5: Excess reservation' AS TestCase,
        CASE WHEN ERROR_NUMBER() = 50107
            THEN 'PASS' ELSE 'FAIL'
        END AS TestResult,
        ERROR_MESSAGE() AS ErrorMessage;

END CATCH;


-- =============================================
-- T6: ALLOCATION VALIDATION TRIGGER
-- Direct insertion with mismatched resource
-- =============================================

BEGIN TRY

    BEGIN TRANSACTION;

    INSERT INTO Allocations (
        RequestItemID,
        InventoryID,
        QuantityAllocated,
        AllocationDate,
        AllocationMode,
        Status
    )
    VALUES (
        @RequestItemID,
        @WrongInventoryID,
        1,
        SYSUTCDATETIME(),
        'Centralized',
        'Confirmed'
    );

    SELECT
        'T6: Resource mismatch trigger' AS TestCase,
        'FAIL' AS TestResult;

    ROLLBACK TRANSACTION;

END TRY
BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    SELECT
        'T6: Resource mismatch trigger' AS TestCase,
        CASE WHEN ERROR_NUMBER() = 50201
            THEN 'PASS' ELSE 'FAIL'
        END AS TestResult,
        ERROR_MESSAGE() AS ErrorMessage;

END CATCH;


-- =============================================
-- T7: AUTOMATIC AUDIT LOGGING
-- =============================================

BEGIN TRY

    BEGIN TRANSACTION;

    UPDATE Inventory
    SET QuantityAvailable = QuantityAvailable - 1
    WHERE InventoryID = @InventoryID;

    SELECT
        'T7: Automatic audit logging' AS TestCase,
        @BeforeLogs AS AuditLogsBefore,
        COUNT_BIG(*) AS AuditLogsAfter,

        CASE
            WHEN COUNT_BIG(*) = @BeforeLogs + 1
            THEN 'PASS'
            ELSE 'FAIL'
        END AS TestResult

    FROM AuditLogs;

    SELECT TOP 1
        LogID,
        TableName,
        RecordID,
        Operation,
        OldValues,
        NewValues,
        PerformedBy,
        LogDate,
        Details

    FROM AuditLogs
    WHERE TableName = 'Inventory'
      AND RecordID = @InventoryID
    ORDER BY LogID DESC;

    ROLLBACK TRANSACTION;

END TRY
BEGIN CATCH

    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;

    SELECT
        'T7: Automatic audit logging' AS TestCase,
        'FAIL' AS TestResult,
        ERROR_MESSAGE() AS ErrorMessage;

END CATCH;


-- =============================================
-- T8: FINAL ROLLBACK VERIFICATION
-- =============================================

SELECT
    'Inventory available quantity' AS Verification,
    CAST(@BeforeStock AS BIGINT) AS BeforeTesting,
    CAST(QuantityAvailable AS BIGINT) AS AfterTesting,
    CASE WHEN QuantityAvailable = @BeforeStock
        THEN 'PASS' ELSE 'FAIL'
    END AS TestResult
FROM Inventory
WHERE InventoryID = @InventoryID

UNION ALL

SELECT
    'Inventory reserved quantity',
    @BeforeReserved,
    QuantityReserved,
    CASE WHEN QuantityReserved = @BeforeReserved
        THEN 'PASS' ELSE 'FAIL'
    END
FROM Inventory
WHERE InventoryID = @InventoryID

UNION ALL

SELECT
    'Allocation count',
    @BeforeAllocations,
    COUNT_BIG(*),
    CASE WHEN COUNT_BIG(*) = @BeforeAllocations
        THEN 'PASS' ELSE 'FAIL'
    END
FROM Allocations

UNION ALL

SELECT
    'Reservation count',
    @BeforeReservations,
    COUNT_BIG(*),
    CASE WHEN COUNT_BIG(*) = @BeforeReservations
        THEN 'PASS' ELSE 'FAIL'
    END
FROM Reservations

UNION ALL

SELECT
    'Audit log count',
    @BeforeLogs,
    COUNT_BIG(*),
    CASE WHEN COUNT_BIG(*) = @BeforeLogs
        THEN 'PASS' ELSE 'FAIL'
    END
FROM AuditLogs;


-- Check that no transaction remains open

SELECT @@TRANCOUNT AS OpenTransactions;