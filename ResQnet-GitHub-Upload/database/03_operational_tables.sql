--Batch B — Operational tables
--table 6 inventory 
USE ResQNet;
GO

CREATE TABLE Inventory (
    InventoryID INT IDENTITY(1,1) PRIMARY KEY,
    CenterID INT NOT NULL,
    ResourceID INT NOT NULL,
    BatchNumber VARCHAR(50) NOT NULL,
    QuantityAvailable INT NOT NULL DEFAULT 0,
    QuantityReserved INT NOT NULL DEFAULT 0,
    ExpiryDate DATE NULL,
    ReceivedDate DATE NOT NULL,
    LastUpdated DATETIME2 NOT NULL
        DEFAULT SYSUTCDATETIME(),

    FOREIGN KEY (CenterID)
        REFERENCES ReliefCenters(CenterID),

    FOREIGN KEY (ResourceID)
        REFERENCES Resources(ResourceID),

    CHECK (QuantityAvailable >= 0),
    CHECK (QuantityReserved >= 0),
    CHECK (QuantityReserved <= QuantityAvailable),
    CHECK (ExpiryDate IS NULL OR ExpiryDate >= ReceivedDate),

    UNIQUE (CenterID, ResourceID, BatchNumber)
);
GO

-- table 7 EmergencyRequests
CREATE TABLE EmergencyRequests (
    RequestID INT IDENTITY(1,1) PRIMARY KEY,
    AreaID INT NOT NULL,
    CenterID INT NOT NULL,
    RequestKey UNIQUEIDENTIFIER NOT NULL
        DEFAULT NEWID(),
    Priority INT NOT NULL
        CHECK (Priority BETWEEN 1 AND 5),
    RequestDate DATETIME2 NOT NULL,
    ReceivedAt DATETIME2 NOT NULL
        DEFAULT SYSUTCDATETIME(),
    RequiredBy DATETIME2 NULL,
    Status VARCHAR(25) NOT NULL
        DEFAULT 'Pending',
    Description VARCHAR(500),

    FOREIGN KEY (AreaID)
        REFERENCES AffectedAreas(AreaID),

    FOREIGN KEY (CenterID)
        REFERENCES ReliefCenters(CenterID),

    UNIQUE (RequestKey),

    CHECK (Status IN (
        'Pending',
        'PartiallyAllocated',
        'Allocated',
        'Dispatched',
        'Completed',
        'Cancelled'
    )),

    CHECK (RequiredBy IS NULL OR RequiredBy >= RequestDate)
);
GO

--Table 8 RequestItems
CREATE TABLE RequestItems (
    RequestItemID INT IDENTITY(1,1) PRIMARY KEY,
    RequestID INT NOT NULL,
    ResourceID INT NOT NULL,
    QuantityRequested INT NOT NULL
        CHECK (QuantityRequested > 0),

    FOREIGN KEY (RequestID)
        REFERENCES EmergencyRequests(RequestID),

    FOREIGN KEY (ResourceID)
        REFERENCES Resources(ResourceID),

    UNIQUE (RequestID, ResourceID)
);
GO

--table 9 Allocations
CREATE TABLE Allocations (
    AllocationID INT IDENTITY(1,1) PRIMARY KEY,
    RequestItemID INT NOT NULL,
    InventoryID INT NOT NULL,
    AllocationKey UNIQUEIDENTIFIER NOT NULL
        DEFAULT NEWID(),
    QuantityAllocated INT NOT NULL
        CHECK (QuantityAllocated > 0),
    AllocationDate DATETIME2 NOT NULL
        DEFAULT SYSUTCDATETIME(),
    AllocationMode VARCHAR(30) NOT NULL
        DEFAULT 'Centralized',
    Status VARCHAR(20) NOT NULL
        DEFAULT 'Confirmed',

    FOREIGN KEY (RequestItemID)
        REFERENCES RequestItems(RequestItemID),

    FOREIGN KEY (InventoryID)
        REFERENCES Inventory(InventoryID),

    UNIQUE (AllocationKey),

    CHECK (AllocationMode IN (
        'Centralized',
        'Distributed',
        'ReservationBased',
        'Eventual'
    )),

    CHECK (Status IN (
        'Pending',
        'Confirmed',
        'Dispatched',
        'Delivered',
        'Cancelled',
        'Conflict'
    ))
);
GO
SELECT
    name AS TableName,
    create_date AS CreatedAt
FROM sys.tables
ORDER BY name;

SELECT COUNT(*) AS TotalTables
FROM sys.tables;