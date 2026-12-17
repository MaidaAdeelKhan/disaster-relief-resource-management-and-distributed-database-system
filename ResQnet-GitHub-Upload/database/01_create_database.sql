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