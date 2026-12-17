USE ResQNet;
GO

CREATE OR ALTER PROCEDURE dbo.usp_AllocateResource
    @RequestItemID INT,
    @InventoryID INT,
    @Quantity INT
AS
BEGIN

    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @RequestID INT;
    DECLARE @RequestedResourceID INT;
    DECLARE @InventoryResourceID INT;
    DECLARE @RequestedQuantity INT;
    DECLARE @AlreadyAllocated BIGINT;
    DECLARE @Available INT;
    DECLARE @Reserved INT;
    DECLARE @CenterID INT;
    DECLARE @ExpiryDate DATE;
    DECLARE @ReceivedDate DATE;
    DECLARE @RequestStatus VARCHAR(25);
    DECLARE @RequestReceivedAt DATETIME2;
    DECLARE @AllocationID INT;
    DECLARE @Now DATETIME2 = SYSUTCDATETIME();

    BEGIN TRY

        IF @Quantity IS NULL OR @Quantity <= 0
            THROW 50001, 'Quantity must be positive.', 1;

        BEGIN TRANSACTION;

        -- Identify parent request
        SELECT @RequestID = RequestID
        FROM dbo.RequestItems
        WHERE RequestItemID = @RequestItemID;

        IF @RequestID IS NULL
            THROW 50002, 'Request item does not exist.', 1;

        -- Lock parent request first
        SELECT
            @RequestStatus = Status,
            @RequestReceivedAt = ReceivedAt
        FROM dbo.EmergencyRequests
            WITH (UPDLOCK, HOLDLOCK)
        WHERE RequestID = @RequestID;

        IF @RequestStatus NOT IN (
            'Pending', 'PartiallyAllocated'
        )
            THROW 50003, 'Request is not eligible.', 1;

        IF @RequestReceivedAt > @Now
            THROW 50004, 'Request has not arrived yet.', 1;

        -- Lock request item
        SELECT
            @RequestedResourceID = ResourceID,
            @RequestedQuantity = QuantityRequested
        FROM dbo.RequestItems
            WITH (UPDLOCK, HOLDLOCK)
        WHERE RequestItemID = @RequestItemID;

        IF @RequestedResourceID IS NULL
            THROW 50002, 'Request item does not exist.', 1;

        -- Lock inventory batch
        SELECT
            @InventoryResourceID = ResourceID,
            @Available = QuantityAvailable,
            @Reserved = QuantityReserved,
            @CenterID = CenterID,
            @ExpiryDate = ExpiryDate,
            @ReceivedDate = ReceivedDate
        FROM dbo.Inventory
            WITH (UPDLOCK, HOLDLOCK)
        WHERE InventoryID = @InventoryID;

        IF @InventoryResourceID IS NULL
            THROW 50005, 'Inventory does not exist.', 1;

        IF @RequestedResourceID <> @InventoryResourceID
            THROW 50006, 'Resource mismatch.', 1;

        IF @ExpiryDate < CAST(@Now AS DATE)
            THROW 50007, 'Inventory has expired.', 1;

        IF @ReceivedDate > CAST(@Now AS DATE)
            THROW 50008, 'Inventory not yet received.', 1;

        IF @Quantity > (@Available - @Reserved)
            THROW 50009, 'Insufficient free stock.', 1;

        -- Check remaining request demand
        SELECT @AlreadyAllocated = ISNULL(
            SUM(CAST(QuantityAllocated AS BIGINT)), 0
        )
        FROM dbo.Allocations
        WHERE RequestItemID = @RequestItemID
          AND Status IN (
              'Confirmed', 'Dispatched', 'Delivered'
          );

        IF @AlreadyAllocated + @Quantity
           > @RequestedQuantity
            THROW 50010, 'Allocation exceeds demand.', 1;

        -- Deduct inventory
        UPDATE dbo.Inventory
        SET QuantityAvailable =
                QuantityAvailable - @Quantity,
            LastUpdated = @Now
        WHERE InventoryID = @InventoryID;

        -- Create allocation
        INSERT INTO dbo.Allocations (
            RequestItemID,
            InventoryID,
            QuantityAllocated,
            AllocationDate,
            AllocationMode,
            Status
        )
        VALUES (
            @RequestItemID,
            @InventoryID,
            @Quantity,
            @Now,
            'Centralized',
            'Confirmed'
        );

        SET @AllocationID = SCOPE_IDENTITY();

        -- Update request status using item-level demand
        IF EXISTS (
            SELECT 1
            FROM dbo.RequestItems ri

            OUTER APPLY (
                SELECT SUM(a.QuantityAllocated)
                    AS Allocated
                FROM dbo.Allocations a
                WHERE a.RequestItemID = ri.RequestItemID
                  AND a.Status IN (
                      'Confirmed',
                      'Dispatched',
                      'Delivered'
                  )
            ) aa

            WHERE ri.RequestID = @RequestID
              AND ISNULL(aa.Allocated, 0)
                  < ri.QuantityRequested
        )
        BEGIN

            UPDATE dbo.EmergencyRequests
            SET Status = 'PartiallyAllocated'
            WHERE RequestID = @RequestID;

        END
        ELSE
        BEGIN

            UPDATE dbo.EmergencyRequests
            SET Status = 'Allocated'
            WHERE RequestID = @RequestID;

        END;

        COMMIT TRANSACTION;

        SELECT
            @AllocationID AS AllocationID,
            @Quantity AS AllocatedQuantity,
            'SUCCESS' AS Result;

    END TRY

    BEGIN CATCH

        IF XACT_STATE() <> 0
            ROLLBACK TRANSACTION;

        THROW;

    END CATCH;

END;
GO
--2 
USE ResQNet;
GO

CREATE OR ALTER PROCEDURE dbo.usp_CreateReservation
    @InventoryID INT,
    @CenterID INT,
    @Quantity INT,
    @DurationHours INT = 24
AS
BEGIN

    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @Available INT;
    DECLARE @Reserved INT;
    DECLARE @ExpiryDate DATE;
    DECLARE @ReceivedDate DATE;
    DECLARE @ReservationID INT;
    DECLARE @Now DATETIME2 = SYSUTCDATETIME();
    DECLARE @ExpiresAt DATETIME2;

    BEGIN TRY

        IF @Quantity IS NULL OR @Quantity <= 0
            THROW 50101, 'Quantity must be positive.', 1;

        IF @DurationHours IS NULL
           OR @DurationHours NOT BETWEEN 1 AND 168
            THROW 50102, 'Duration must be 1-168 hours.', 1;

        BEGIN TRANSACTION;

        IF NOT EXISTS (
            SELECT 1
            FROM dbo.ReliefCenters
            WHERE CenterID = @CenterID
        )
            THROW 50103, 'Relief center does not exist.', 1;

        -- Lock inventory batch
        SELECT
            @Available = QuantityAvailable,
            @Reserved = QuantityReserved,
            @ExpiryDate = ExpiryDate,
            @ReceivedDate = ReceivedDate
        FROM dbo.Inventory
            WITH (UPDLOCK, HOLDLOCK)
        WHERE InventoryID = @InventoryID;

        IF @Available IS NULL
            THROW 50104, 'Inventory does not exist.', 1;

        IF @ExpiryDate < CAST(@Now AS DATE)
            THROW 50105, 'Inventory has expired.', 1;

        IF @ReceivedDate > CAST(@Now AS DATE)
            THROW 50106, 'Inventory not yet received.', 1;

        IF @Quantity > (@Available - @Reserved)
            THROW 50107, 'Insufficient free stock.', 1;

        SET @ExpiresAt = DATEADD(
            HOUR, @DurationHours, @Now
        );

        IF @ExpiryDate IS NOT NULL
           AND @ExpiresAt >= DATEADD(
               DAY, 1, CAST(@ExpiryDate AS DATETIME2)
           )
            THROW 50108, 'Reservation exceeds stock expiry.', 1;

        -- Increase reserved quantity
        UPDATE dbo.Inventory
        SET QuantityReserved =
                QuantityReserved + @Quantity,
            LastUpdated = @Now
        WHERE InventoryID = @InventoryID;

        -- Create reservation
        INSERT INTO dbo.Reservations (
            InventoryID,
            CenterID,
            ReservedQuantity,
            UsedQuantity,
            ReservedAt,
            ExpiresAt,
            Status
        )
        VALUES (
            @InventoryID,
            @CenterID,
            @Quantity,
            0,
            @Now,
            @ExpiresAt,
            'Active'
        );

        SET @ReservationID = SCOPE_IDENTITY();

        COMMIT TRANSACTION;

        SELECT
            @ReservationID AS ReservationID,
            @Quantity AS ReservedQuantity,
            @ExpiresAt AS ExpiresAt,
            'SUCCESS' AS Result;

    END TRY

    BEGIN CATCH

        IF XACT_STATE() <> 0
            ROLLBACK TRANSACTION;

        THROW;

    END CATCH;

END;
GO
--verify
USE ResQNet;
GO

-- Verify procedure creation

SELECT
    name AS ProcedureName,
    type_desc AS ObjectType,
    create_date AS CreatedAt
FROM sys.procedures
WHERE name IN (
    'usp_AllocateResource',
    'usp_CreateReservation'
);


-- Verify procedure parameters

SELECT
    OBJECT_NAME(object_id) AS ProcedureName,
    name AS ParameterName,
    TYPE_NAME(user_type_id) AS DataType
FROM sys.parameters
WHERE object_id IN (
    OBJECT_ID('dbo.usp_AllocateResource'),
    OBJECT_ID('dbo.usp_CreateReservation')
)
ORDER BY object_id, parameter_id;