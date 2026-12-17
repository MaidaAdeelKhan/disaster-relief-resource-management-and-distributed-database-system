USE ResQNet;
GO

SELECT
    t.name AS TableName,
    i.name AS IndexName,
    i.type_desc AS IndexType,
    i.is_primary_key AS IsPrimaryKey,
    i.is_unique AS IsUnique
FROM sys.indexes i
JOIN sys.tables t
    ON i.object_id = t.object_id
WHERE i.index_id > 0
ORDER BY t.name, i.index_id;