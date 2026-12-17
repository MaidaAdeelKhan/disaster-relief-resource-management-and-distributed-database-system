USE ResQNet;
GO

SELECT DB_NAME() AS CurrentDatabase;

--Table 1 ReliefCenters
USE ResQNet;
GO

CREATE TABLE ReliefCenters (
    CenterID INT IDENTITY(1,1) PRIMARY KEY,
    CenterName VARCHAR(100) NOT NULL UNIQUE,
    Region VARCHAR(100) NOT NULL,
    Address VARCHAR(250),
    StorageCapacity INT NOT NULL
        CHECK (StorageCapacity > 0),
    NetworkStatus VARCHAR(20) NOT NULL
        DEFAULT 'Online'
        CHECK (NetworkStatus IN ('Online', 'Offline')),
    CreatedAt DATETIME2 NOT NULL
        DEFAULT SYSUTCDATETIME()
);
GO

--Table 2 Disasters
CREATE TABLE Disasters (
    DisasterID INT IDENTITY(1,1) PRIMARY KEY,
    DisasterName VARCHAR(150) NOT NULL,
    DisasterType VARCHAR(30) NOT NULL
        CHECK (DisasterType IN (
            'Flood', 'Earthquake', 'Fire',
            'Landslide', 'Heatwave', 'Other'
        )),
    Severity INT NOT NULL
        CHECK (Severity BETWEEN 1 AND 5),
    StartDate DATETIME2 NOT NULL,
    EndDate DATETIME2 NULL,
    Status VARCHAR(20) NOT NULL
        DEFAULT 'Active'
        CHECK (Status IN ('Active', 'Resolved')),
    CHECK (EndDate IS NULL OR EndDate >= StartDate)
);
GO

--Table 3 AffectedAreas
CREATE TABLE AffectedAreas (
    AreaID INT IDENTITY(1,1) PRIMARY KEY,
    DisasterID INT NOT NULL,
    AreaName VARCHAR(150) NOT NULL,
    District VARCHAR(100) NOT NULL,
    PopulationAffected INT NOT NULL
        CHECK (PopulationAffected >= 0),
    Latitude DECIMAL(9,6),
    Longitude DECIMAL(9,6),
    Accessibility VARCHAR(20) NOT NULL
        DEFAULT 'Accessible'
        CHECK (Accessibility IN (
            'Accessible', 'Restricted', 'Blocked'
        )),
    FOREIGN KEY (DisasterID)
        REFERENCES Disasters(DisasterID),
    CHECK (Latitude BETWEEN -90 AND 90),
    CHECK (Longitude BETWEEN -180 AND 180)
);
GO
--Table 4 ResourceCategories 
CREATE TABLE ResourceCategories (
    CategoryID INT IDENTITY(1,1) PRIMARY KEY,
    CategoryName VARCHAR(100) NOT NULL UNIQUE,
    Description VARCHAR(250)
);
GO

--Table 5 Recourses
CREATE TABLE Resources (
    ResourceID INT IDENTITY(1,1) PRIMARY KEY,
    CategoryID INT NOT NULL,
    ResourceName VARCHAR(150) NOT NULL UNIQUE,
    UnitOfMeasure VARCHAR(30) NOT NULL,
    IsPerishable BIT NOT NULL DEFAULT 0,
    UnitCost DECIMAL(12,2) NOT NULL
        CHECK (UnitCost >= 0),
    FOREIGN KEY (CategoryID)
        REFERENCES ResourceCategories(CategoryID)
);
GO

--table creation verification
SELECT
    name AS TableName,
    create_date AS CreatedAt
FROM sys.tables
ORDER BY name;

