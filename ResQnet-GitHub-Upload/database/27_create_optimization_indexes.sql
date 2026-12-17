USE ResQNet;
GO

-- Index 1: Demand fulfillment and critical shortages

CREATE NONCLUSTERED INDEX IX_Requests_Status_Center
ON dbo.EmergencyRequests (
    Status,
    CenterID
)
INCLUDE (
    Priority
);
GO

-- Index 2: Regional demand aggregation

CREATE NONCLUSTERED INDEX IX_Requests_Center
ON dbo.EmergencyRequests (
    CenterID
);
GO

-- Index 3: Overdue emergency requests

CREATE NONCLUSTERED INDEX IX_Requests_Overdue
ON dbo.EmergencyRequests (
    RequiredBy,
    Priority DESC
)
INCLUDE (
    CenterID,
    AreaID,
    RequestDate,
    Status
);
GO

-- Index 4: Shipment performance

CREATE NONCLUSTERED INDEX IX_Shipments_Status_Delivery
ON dbo.Shipments (
    Status,
    ActualDelivery
)
INCLUDE (
    AllocationID,
    DispatchDate,
    ExpectedDelivery
);
GO

-- Verify newly created indexes

SELECT
    t.name AS TableName,
    i.name AS IndexName,
    i.type_desc AS IndexType,
    i.is_disabled AS IsDisabled,
    i.has_filter AS HasFilter

FROM sys.indexes i

JOIN sys.tables t
    ON i.object_id = t.object_id

WHERE i.name IN (
    'IX_Requests_Status_Center',
    'IX_Requests_Center',
    'IX_Requests_Overdue',
    'IX_Shipments_Status_Delivery'
)

ORDER BY t.name, i.name;