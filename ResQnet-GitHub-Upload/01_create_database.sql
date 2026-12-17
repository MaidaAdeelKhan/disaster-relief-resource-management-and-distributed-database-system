USE master;
GO

IF DB_ID('ResQNet') IS NULL
BEGIN
    CREATE DATABASE ResQNet;
END;
GO

USE ResQNet;
GO

ALTER DATABASE ResQNet
SET RECOVERY FULL;
GO

SELECT 
    name,
    state_desc,
    recovery_model_desc
FROM sys.databases
WHERE name = 'ResQNet';

SELECT
    fk.name AS ForeignKeyName,
    OBJECT_NAME(fk.parent_object_id) AS ChildTable,
    OBJECT_NAME(fk.referenced_object_id) AS ParentTable
FROM sys.foreign_keys AS fk
ORDER BY ChildTable, ParentTable;


--verification
USE ResQNet;
GO

SELECT 'ReliefCenters' AS TableName,
       COUNT(*) AS TotalRecords
FROM ReliefCenters

UNION ALL

SELECT 'Disasters', COUNT(*)
FROM Disasters

UNION ALL

SELECT 'AffectedAreas', COUNT(*)
FROM AffectedAreas

UNION ALL

SELECT 'ResourceCategories', COUNT(*)
FROM ResourceCategories

UNION ALL

SELECT 'Resources', COUNT(*)
FROM Resources;

SELECT TOP 5 *
FROM Resources
ORDER BY ResourceID;

USE ResQNet;
GO

SELECT COUNT(*) AS TotalInventoryRecords
FROM Inventory;

--Regional distribution
SELECT
    c.CenterName,
    COUNT(*) AS InventoryRecords
FROM Inventory i
JOIN ReliefCenters c
    ON i.CenterID = c.CenterID
GROUP BY c.CenterName;

--Stock Condition 
SELECT
    CASE
        WHEN QuantityAvailable = 0
            THEN 'Out of Stock'
        WHEN QuantityAvailable <= 5
            THEN 'Low Stock'
        ELSE 'Available'
    END AS StockCondition,
    COUNT(*) AS TotalBatches
FROM Inventory
GROUP BY
    CASE
        WHEN QuantityAvailable = 0
            THEN 'Out of Stock'
        WHEN QuantityAvailable <= 5
            THEN 'Low Stock'
        ELSE 'Available'
    END;

--Expiry Condition
DECLARE @ReferenceDate DATE = '2026-12-01';

SELECT
    CASE
        WHEN ExpiryDate IS NULL
            THEN 'Non-Perishable'
        WHEN ExpiryDate < @ReferenceDate
            THEN 'Expired'
        WHEN ExpiryDate <= DATEADD(
            DAY, 30, @ReferenceDate
        )
            THEN 'Near Expiry'
        ELSE 'Valid'
    END AS ExpiryCondition,
    COUNT(*) AS TotalBatches
FROM Inventory
GROUP BY
    CASE
        WHEN ExpiryDate IS NULL
            THEN 'Non-Perishable'
        WHEN ExpiryDate < @ReferenceDate
            THEN 'Expired'
        WHEN ExpiryDate <= DATEADD(
            DAY, 30, @ReferenceDate
        )
            THEN 'Near Expiry'
        ELSE 'Valid'
    END;


USE ResQNet;
GO

DBCC CHECKDB ('ResQNet') WITH NO_INFOMSGS;

DBCC CHECKCONSTRAINTS WITH ALL_CONSTRAINTS;

SELECT
    name AS DatabaseName,
    recovery_model_desc AS RecoveryModel,
    state_desc AS DatabaseState
FROM sys.databases
WHERE name = 'ResQNet';

USE master;
GO

BACKUP DATABASE ResQNet
TO DISK = 'C:\Users\user\Desktop\ResQNet\backups\ResQNet_Baseline.bak'
WITH
    INIT,
    CHECKSUM,
    NAME = 'ResQNet Baseline Full Backup',
    DESCRIPTION = 'Initial dataset containing 631111 records',
    STATS = 10;
GO

SELECT SERVERPROPERTY('InstanceDefaultBackupPath')
AS BackupPath;

USE master;
GO

DECLARE @BackupPath NVARCHAR(4000);

SET @BackupPath =
    CAST(SERVERPROPERTY('InstanceDefaultBackupPath')
    AS NVARCHAR(4000))
    + '\ResQNet_Baseline.bak';

BACKUP DATABASE ResQNet
TO DISK = @BackupPath
WITH
    INIT,
    CHECKSUM,
    NAME = 'ResQNet Baseline Full Backup',
    DESCRIPTION = 'Initial dataset containing 631111 records',
    STATS = 10;

SELECT @BackupPath AS BackupFileLocation;

--verify backup
USE master;
GO

DECLARE @BackupPath NVARCHAR(4000);

SET @BackupPath =
    CAST(SERVERPROPERTY('InstanceDefaultBackupPath')
    AS NVARCHAR(4000))
    + '\ResQNet_Baseline.bak';

RESTORE VERIFYONLY
FROM DISK = @BackupPath
WITH CHECKSUM;