USE US_Accidents;
GO

SELECT
    OBJECT_NAME(fk.parent_object_id)                                AS [From Table],
    COL_NAME(fkc.parent_object_id, fkc.parent_column_id)            AS [From Column],
    OBJECT_NAME(fk.referenced_object_id)                            AS [To Table],
    COL_NAME(fkc.referenced_object_id, fkc.referenced_column_id)    AS [To Column],
    'Many to one (*:1)'                                             AS Cardinality,
    CASE WHEN fk.is_disabled = 0 THEN 'Active' ELSE 'Disabled' END  AS Status,
    CASE WHEN fk.is_not_trusted = 0 THEN 'Trusted' ELSE 'Not trusted' END AS Integrity
FROM sys.foreign_keys fk
JOIN sys.foreign_key_columns fkc ON fkc.constraint_object_id = fk.object_id
WHERE OBJECT_NAME(fk.parent_object_id) = 'Fact Accidents'
ORDER BY [To Table];
GO

SELECT
    [Orphan Date]     = SUM(CASE WHEN d.[Date]         IS NULL THEN 1 ELSE 0 END),
    [Orphan Location] = SUM(CASE WHEN l.[Location Key] IS NULL THEN 1 ELSE 0 END),
    [Orphan Light]    = SUM(CASE WHEN lt.[Light Key]   IS NULL THEN 1 ELSE 0 END),
    [Orphan Road]     = SUM(CASE WHEN r.[Road Key]     IS NULL THEN 1 ELSE 0 END)
FROM dbo.[Fact Accidents] f
LEFT JOIN dbo.[Dim Date]          d  ON d.[Date]          = f.[Start Date]
LEFT JOIN dbo.[Dim Location]      l  ON l.[Location Key]  = f.[Location Key]
LEFT JOIN dbo.[Dim Light]         lt ON lt.[Light Key]    = f.[Light Key]
LEFT JOIN dbo.[Dim Road Features] r  ON r.[Road Key]      = f.[Road Key];
GO

SELECT MIN([Date]) AS [First Date], MAX([Date]) AS [Last Date], COUNT(*) AS [Rows],
       DATEDIFF(DAY, MIN([Date]), MAX([Date])) + 1 AS [Expected Days]
FROM dbo.[Dim Date];
GO

SELECT COUNT(*) AS [Fact Accidents Columns]
FROM sys.columns WHERE object_id = OBJECT_ID('dbo.[Fact Accidents]');
GO
