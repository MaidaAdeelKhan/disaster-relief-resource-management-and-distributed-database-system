--Batch C — Logistics and control tables
--Table 10 shipment
USE ResQNet;
GO

CREATE TABLE Shipments (
    ShipmentID INT IDENTITY(1,1) PRIMARY KEY,
    AllocationID INT NOT NULL,
    TrackingNumber VARCHAR(50) NOT NULL UNIQUE,
    VehicleNumber VARCHAR(30),
    DriverName VARCHAR(100),
    QuantityShipped INT NOT NULL
        CHECK (QuantityShipped > 0),
    DispatchDate DATETIME2 NULL,
    ExpectedDelivery DATETIME2 NULL,
    ActualDelivery DATETIME2 NULL,
    Status VARCHAR(25) NOT NULL DEFAULT 'Scheduled',

    FOREIGN KEY (AllocationID)
        REFERENCES Allocations(AllocationID),

    CHECK (Status IN (
        'Scheduled',
        'InTransit',
        'Delivered',
        'Delayed',
        'Cancelled'
    )),

    CHECK (ExpectedDelivery IS NULL OR
           DispatchDate IS NULL OR
           ExpectedDelivery >= DispatchDate),

    CHECK (ActualDelivery IS NULL OR
           (DispatchDate IS NOT NULL AND
            ActualDelivery >= DispatchDate)),

    CHECK (Status <> 'Delivered' OR
           ActualDelivery IS NOT NULL)
);
GO

--Table 11 Reservation
CREATE TABLE Reservations (
    ReservationID INT IDENTITY(1,1) PRIMARY KEY,
    InventoryID INT NOT NULL,
    CenterID INT NOT NULL,
    ReservationKey UNIQUEIDENTIFIER NOT NULL
        DEFAULT NEWID() UNIQUE,
    ReservedQuantity INT NOT NULL
        CHECK (ReservedQuantity > 0),
    UsedQuantity INT NOT NULL DEFAULT 0,
    ReservedAt DATETIME2 NOT NULL
        DEFAULT SYSUTCDATETIME(),
    ExpiresAt DATETIME2 NOT NULL,
    Status VARCHAR(20) NOT NULL DEFAULT 'Active',

    FOREIGN KEY (InventoryID)
        REFERENCES Inventory(InventoryID),

    FOREIGN KEY (CenterID)
        REFERENCES ReliefCenters(CenterID),

    CHECK (UsedQuantity >= 0),
    CHECK (UsedQuantity <= ReservedQuantity),
    CHECK (ExpiresAt > ReservedAt),

    CHECK (Status IN (
        'Active',
        'Consumed',
        'Expired',
        'Released'
    ))
);
GO

--Table 12 AuditLogs
CREATE TABLE AuditLogs (
    LogID BIGINT IDENTITY(1,1) PRIMARY KEY,
    CenterID INT NULL,
    TableName VARCHAR(100) NOT NULL,
    RecordID BIGINT NULL,
    Operation VARCHAR(30) NOT NULL,
    OldValues NVARCHAR(MAX) NULL,
    NewValues NVARCHAR(MAX) NULL,
    PerformedBy VARCHAR(128) NOT NULL
        DEFAULT SUSER_SNAME(),
    LogDate DATETIME2 NOT NULL
        DEFAULT SYSUTCDATETIME(),
    Details NVARCHAR(500),

    FOREIGN KEY (CenterID)
        REFERENCES ReliefCenters(CenterID),

    CHECK (Operation IN (
        'INSERT',
        'UPDATE',
        'DELETE',
        'ALLOCATE',
        'RESERVE',
        'RELEASE',
        'CONFLICT',
        'RECONCILE',
        'SYNC',
        'FAILURE'
    )),

    CHECK (OldValues IS NULL OR ISJSON(OldValues) = 1),
    CHECK (NewValues IS NULL OR ISJSON(NewValues) = 1)
);
GO

USE ResQNet;
GO

SELECT
    ROW_NUMBER() OVER (ORDER BY name) AS SrNo,
    name AS TableName,
    create_date AS CreatedAt
FROM sys.tables
ORDER BY name;

SELECT COUNT(*) AS TotalTables
FROM sys.tables;