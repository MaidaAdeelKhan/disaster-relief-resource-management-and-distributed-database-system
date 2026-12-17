USE ResQNet;
GO

CREATE OR ALTER TRIGGER dbo.trg_ValidateAllocation
ON dbo.Allocations
AFTER INSERT, UPDATE
AS
BEGIN

    SET NOCOUNT ON;

    -- 1. Validate resource matching

    IF EXISTS (
        SELECT 1
        FROM inserted a
        JOIN dbo.RequestItems ri
            ON a.RequestItemID = ri.RequestItemID
        JOIN dbo.Inventory i
            ON a.InventoryID = i.InventoryID
        WHERE ri.ResourceID <> i.ResourceID
    )
    BEGIN
        THROW 50201, 'Allocation rejected: Resource mismatch.', 1;
    END;


    -- 2. Validate allocation dates

    IF EXISTS (
        SELECT 1
        FROM inserted a
        JOIN dbo.Inventory i
            ON a.InventoryID = i.InventoryID
        JOIN dbo.RequestItems ri
            ON a.RequestItemID = ri.RequestItemID
        JOIN dbo.EmergencyRequests er
            ON ri.RequestID = er.RequestID
        WHERE
            i.ExpiryDate < CAST(a.AllocationDate AS DATE)
            OR i.ReceivedDate > CAST(a.AllocationDate AS DATE)
            OR a.AllocationDate < er.ReceivedAt
    )
    BEGIN
        THROW 50202, 'Allocation rejected: Invalid allocation date.', 1;
    END;


    -- 3. Prevent allocation beyond requested quantity

    IF EXISTS (
        SELECT ri.RequestItemID
        FROM dbo.RequestItems ri

        JOIN dbo.Allocations a
            ON ri.RequestItemID = a.RequestItemID

        WHERE ri.RequestItemID IN (
            SELECT RequestItemID
            FROM inserted
        )

        AND a.Status IN (
            'Confirmed',
            'Dispatched',
            'Delivered'
        )

        GROUP BY
            ri.RequestItemID,
            ri.QuantityRequested

        HAVING SUM(
            CAST(a.QuantityAllocated AS BIGINT)
        ) > ri.QuantityRequested
    )
    BEGIN
        THROW 50203, 'Allocation rejected: Requested quantity exceeded.', 1;
    END;

END;
GO

--2
USE ResQNet;
GO

CREATE OR ALTER TRIGGER dbo.trg_AuditInventoryChanges
ON dbo.Inventory
AFTER UPDATE
AS
BEGIN

    SET NOCOUNT ON;

    INSERT INTO dbo.AuditLogs (
        CenterID,
        TableName,
        RecordID,
        Operation,
        OldValues,
        NewValues,
        PerformedBy,
        LogDate,
        Details
    )

    SELECT
        i.CenterID,
        'Inventory',
        i.InventoryID,
        'UPDATE',

        -- Previous values in JSON format

        (
            SELECT
                d.QuantityAvailable AS QuantityAvailable,
                d.QuantityReserved AS QuantityReserved,

                d.QuantityAvailable - d.QuantityReserved
                    AS FreeStock

            FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
        ),

        -- Updated values in JSON format

        (
            SELECT
                i.QuantityAvailable AS QuantityAvailable,
                i.QuantityReserved AS QuantityReserved,

                i.QuantityAvailable - i.QuantityReserved
                    AS FreeStock

            FOR JSON PATH, WITHOUT_ARRAY_WRAPPER
        ),

        ORIGINAL_LOGIN(),

        SYSUTCDATETIME(),

        CASE

            WHEN i.QuantityAvailable <> d.QuantityAvailable
             AND i.QuantityReserved <> d.QuantityReserved
                THEN 'Available and reserved quantities changed'

            WHEN i.QuantityAvailable <> d.QuantityAvailable
                THEN 'Available inventory quantity changed'

            ELSE 'Reserved inventory quantity changed'

        END

    FROM inserted i

    JOIN deleted d
        ON i.InventoryID = d.InventoryID

    WHERE
        i.QuantityAvailable <> d.QuantityAvailable
        OR i.QuantityReserved <> d.QuantityReserved;

END;
GO

--verify
USE ResQNet;
GO

-- TEST 1: Verify trigger creation

SELECT
    t.name AS TriggerName,
    OBJECT_NAME(t.parent_id) AS TableName,

    CASE
        WHEN t.is_disabled = 0
            THEN 'Enabled'
        ELSE 'Disabled'
    END AS TriggerStatus,

    t.create_date AS CreatedAt

FROM sys.triggers t

WHERE t.name IN (
    'trg_ValidateAllocation',
    'trg_AuditInventoryChanges'
);


-- TEST 2: Verify trigger events

SELECT
    t.name AS TriggerName,
    e.type_desc AS TriggerEvent

FROM sys.triggers t

JOIN sys.trigger_events e
    ON t.object_id = e.object_id

WHERE t.name IN (
    'trg_ValidateAllocation',
    'trg_AuditInventoryChanges'
);


-- TEST 3: Verify trigger type

SELECT
    name AS TriggerName,

    CASE
        WHEN is_instead_of_trigger = 1
            THEN 'INSTEAD OF'
        ELSE 'AFTER'
    END AS TriggerType

FROM sys.triggers

WHERE name IN (
    'trg_ValidateAllocation',
    'trg_AuditInventoryChanges'
);


-- TEST 4: Record current audit log count

SELECT COUNT(*) AS CurrentAuditLogCount
FROM AuditLogs;