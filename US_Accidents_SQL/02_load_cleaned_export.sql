USE US_Accidents;
GO

DROP TABLE IF EXISTS stg.Accidents_Raw, stg.Accidents_Typed, stg.Accidents_Clean,
                     stg.State_Wind_Median, stg.Precip_By_Weather, stg.State_Weather_Medians,
                     stg.State_Timezone_Lookup, stg.City_Airport_Lookup, stg.City_Zipcode_Lookup,
                     stg.City_Name_Map;
DROP FUNCTION IF EXISTS dbo.fn_ProperCase;
GO

DECLARE @expected TABLE (Table_Name SYSNAME);
INSERT INTO @expected VALUES
    ('Fact Accidents'), ('Dim Date'), ('Dim Light'), ('Dim Location'), ('Dim Road Features'),
    ('Dim Severity'), ('Dim Weather'), ('Dim Wind Direction'), ('Metric Selector');

SELECT
    e.Table_Name,
    CASE WHEN t.object_id IS NULL THEN 'MISSING - export it from DAX Studio' ELSE 'OK' END AS Status,
    (SELECT SUM(p.rows) FROM sys.partitions p
     WHERE p.object_id = t.object_id AND p.index_id IN (0, 1))                            AS Row_Count
FROM @expected e
LEFT JOIN sys.tables t
       ON t.name = e.Table_Name AND t.schema_id = SCHEMA_ID('stg')
ORDER BY e.Table_Name;

IF EXISTS (SELECT 1 FROM @expected e
           WHERE OBJECT_ID(QUOTENAME('stg') + '.' + QUOTENAME(e.Table_Name)) IS NULL)
    THROW 50001, 'Some exported tables are missing in the stg schema. Export them from DAX Studio first.', 1;
GO

SELECT t.name AS Table_Name, c.column_id, c.name AS Column_Name, ty.name AS Data_Type
FROM sys.tables t
JOIN sys.columns c ON c.object_id = t.object_id
JOIN sys.types  ty ON ty.user_type_id = c.user_type_id
WHERE t.schema_id = SCHEMA_ID('stg')
ORDER BY t.name, c.column_id;
GO
