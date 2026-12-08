USE US_Accidents;
GO

-- ============================================================================
-- 06 – Presentation queries
-- Business questions answered directly on the star schema (Fact + Dim joins).
-- Each query is self-contained: highlight one block in SSMS and press F5.
-- ============================================================================


-- Q1. Headline KPIs (the Power BI KPI cards)
SELECT
    COUNT_BIG(*)                                                        AS [Total Accidents],
    COUNT(DISTINCT l.State)                                             AS [States],
    COUNT(DISTINCT l.City)                                              AS [Cities],
    CAST(AVG(CAST(f.Severity AS DECIMAL(4,2))) AS DECIMAL(4,2))         AS [Avg Severity],
    CAST(100.0 * SUM(CASE WHEN f.Severity >= 3 THEN 1 ELSE 0 END)
               / COUNT(*) AS DECIMAL(5,2))                              AS [% High or Severe],
    AVG(CAST(f.[Duration (min)] AS BIGINT))                                           AS [Avg Duration (min)],
    CAST(AVG(f.[Distance(mi)]) AS DECIMAL(6,3))                         AS [Avg Distance (mi)]
FROM dbo.[Fact Accidents] f
JOIN dbo.[Dim Location] l ON l.[Location Key] = f.[Location Key];
GO


-- Q2. Accidents per year with year-over-year growth (LAG window function)
--     Note: 2023 only contains Q1 (Jan–Mar), so its YoY drop is not a real decline.
WITH yearly AS
(
    SELECT d.[Year], COUNT_BIG(*) AS Accidents
    FROM dbo.[Fact Accidents] f
    JOIN dbo.[Dim Date] d ON d.[Date] = f.[Start Date]
    GROUP BY d.[Year]
)
SELECT
    [Year],
    Accidents,
    LAG(Accidents) OVER (ORDER BY [Year])                               AS [Previous Year],
    CAST(100.0 * (Accidents - LAG(Accidents) OVER (ORDER BY [Year]))
               / LAG(Accidents) OVER (ORDER BY [Year]) AS DECIMAL(6,1)) AS [YoY Growth %]
FROM yearly
ORDER BY [Year];
GO


-- Q3. Top 10 states and their share of all accidents
SELECT TOP (10)
    l.State,
    COUNT_BIG(*)                                                        AS Accidents,
    CAST(100.0 * COUNT_BIG(*) / SUM(COUNT_BIG(*)) OVER () AS DECIMAL(5,2)) AS [% of Total]
FROM dbo.[Fact Accidents] f
JOIN dbo.[Dim Location] l ON l.[Location Key] = f.[Location Key]
GROUP BY l.State
ORDER BY Accidents DESC;
GO


-- Q4. Top 10 cities, ranked
SELECT TOP (10)
    RANK() OVER (ORDER BY COUNT_BIG(*) DESC)                            AS [Rank],
    l.City,
    l.State,
    COUNT_BIG(*)                                                        AS Accidents,
    CAST(AVG(CAST(f.Severity AS DECIMAL(4,2))) AS DECIMAL(4,2))         AS [Avg Severity]
FROM dbo.[Fact Accidents] f
JOIN dbo.[Dim Location] l ON l.[Location Key] = f.[Location Key]
GROUP BY l.City, l.State
ORDER BY Accidents DESC;
GO


-- Q5. The #1 state in every year (ROW_NUMBER per partition)
WITH state_year AS
(
    SELECT d.[Year], l.State, COUNT_BIG(*) AS Accidents,
           ROW_NUMBER() OVER (PARTITION BY d.[Year] ORDER BY COUNT_BIG(*) DESC) AS rn
    FROM dbo.[Fact Accidents] f
    JOIN dbo.[Dim Date]     d ON d.[Date]         = f.[Start Date]
    JOIN dbo.[Dim Location] l ON l.[Location Key] = f.[Location Key]
    GROUP BY d.[Year], l.State
)
SELECT [Year], State AS [Top State], Accidents
FROM state_year
WHERE rn = 1
ORDER BY [Year];
GO


-- Q6. Accidents by hour of day – rush-hour peaks
SELECT
    f.[Start Hour]                                                      AS [Hour],
    COUNT_BIG(*)                                                        AS Accidents,
    CASE WHEN f.[Start Hour] BETWEEN 7 AND 9  THEN 'Morning rush'
         WHEN f.[Start Hour] BETWEEN 16 AND 18 THEN 'Evening rush'
         ELSE '' END                                                    AS [Period]
FROM dbo.[Fact Accidents] f
GROUP BY f.[Start Hour]
ORDER BY f.[Start Hour];
GO


-- Q7. Accidents by weekday (weekday vs weekend)
SELECT
    d.[Weekday Name],
    COUNT_BIG(*)                                                        AS Accidents,
    CAST(100.0 * COUNT_BIG(*) / SUM(COUNT_BIG(*)) OVER () AS DECIMAL(5,2)) AS [% of Total],
    CASE WHEN d.[Weekday Name] IN ('Saturday', 'Sunday') THEN 'Weekend' ELSE 'Weekday' END AS [Day Type]
FROM dbo.[Fact Accidents] f
JOIN dbo.[Dim Date] d ON d.[Date] = f.[Start Date]
GROUP BY d.[Weekday Name], d.[Weekday Number]
ORDER BY d.[Weekday Number];
GO


-- Q8. Monthly seasonality (all years combined)
SELECT
    d.[Month Name],
    COUNT_BIG(*)                                                        AS Accidents,
    CAST(AVG(CAST(f.Severity AS DECIMAL(4,2))) AS DECIMAL(4,2))         AS [Avg Severity]
FROM dbo.[Fact Accidents] f
JOIN dbo.[Dim Date] d ON d.[Date] = f.[Start Date]
GROUP BY d.[Month Name], d.[Month Number]
ORDER BY d.[Month Number];
GO


-- Q9. Cumulative accidents over time (running total per quarter)
SELECT
    d.[Year],
    d.[Quarter],
    COUNT_BIG(*)                                                        AS Accidents,
    SUM(COUNT_BIG(*)) OVER (ORDER BY d.[Year], d.[Quarter]
                            ROWS UNBOUNDED PRECEDING)                   AS [Running Total]
FROM dbo.[Fact Accidents] f
JOIN dbo.[Dim Date] d ON d.[Date] = f.[Start Date]
GROUP BY d.[Year], d.[Quarter]
ORDER BY d.[Year], d.[Quarter];
GO


-- Q10. Weather group impact: volume, severity, visibility and duration
SELECT
    w.[Weather Group],
    COUNT_BIG(*)                                                        AS Accidents,
    CAST(AVG(CAST(f.Severity AS DECIMAL(4,2))) AS DECIMAL(4,2))         AS [Avg Severity],
    CAST(100.0 * SUM(CASE WHEN f.Severity >= 3 THEN 1 ELSE 0 END)
               / COUNT(*) AS DECIMAL(5,2))                              AS [% High or Severe],
    CAST(AVG(f.[Visibility(mi)]) AS DECIMAL(5,2))                       AS [Avg Visibility (mi)],
    AVG(CAST(f.[Duration (min)] AS BIGINT))                                           AS [Avg Duration (min)]
FROM dbo.[Fact Accidents] f
JOIN dbo.[Dim Weather] w ON w.Weather_Condition = f.Weather_Condition
GROUP BY w.[Weather Group]
ORDER BY Accidents DESC;
GO


-- Q11. Severity mix in Day vs Night (pivot)
SELECT
    lt.Sunrise_Sunset                                                   AS [Light],
    COUNT_BIG(*)                                                        AS Accidents,
    SUM(CASE WHEN s.[Severity Label] = 'Low'      THEN 1 ELSE 0 END)    AS [Low],
    SUM(CASE WHEN s.[Severity Label] = 'Moderate' THEN 1 ELSE 0 END)    AS [Moderate],
    SUM(CASE WHEN s.[Severity Label] = 'High'     THEN 1 ELSE 0 END)    AS [High],
    SUM(CASE WHEN s.[Severity Label] = 'Severe'   THEN 1 ELSE 0 END)    AS [Severe],
    CAST(100.0 * SUM(CASE WHEN f.Severity = 4 THEN 1 ELSE 0 END)
               / COUNT(*) AS DECIMAL(5,2))                              AS [% Severe]
FROM dbo.[Fact Accidents] f
JOIN dbo.[Dim Light]    lt ON lt.[Light Key] = f.[Light Key]
JOIN dbo.[Dim Severity] s  ON s.Severity     = f.Severity
WHERE lt.Sunrise_Sunset <> 'Unknown'
GROUP BY lt.Sunrise_Sunset;
GO


-- Q12. Road features near the accident (unpivot of 12 flag columns)
WITH per_road AS
(
    SELECT f.[Road Key],
           COUNT_BIG(*)                                           AS Accidents,
           SUM(CASE WHEN f.Severity >= 3 THEN 1 ELSE 0 END)       AS HighSevere
    FROM dbo.[Fact Accidents] f
    GROUP BY f.[Road Key]
)
SELECT
    v.Feature,
    SUM(p.Accidents)                                                    AS Accidents,
    CAST(100.0 * SUM(p.Accidents) / (SELECT SUM(Accidents) FROM per_road)
         AS DECIMAL(5,2))                                               AS [% of All Accidents],
    CAST(100.0 * SUM(p.HighSevere) / SUM(p.Accidents) AS DECIMAL(5,2))  AS [% High or Severe]
FROM per_road p
JOIN dbo.[Dim Road Features] r ON r.[Road Key] = p.[Road Key]
CROSS APPLY (VALUES
    ('Amenity', r.Amenity), ('Bump', r.Bump), ('Crossing', r.Crossing), ('Give Way', r.Give_Way),
    ('Junction', r.Junction), ('No Exit', r.No_Exit), ('Railway', r.Railway),
    ('Roundabout', r.Roundabout), ('Station', r.Station), ('Stop', r.Stop),
    ('Traffic Calming', r.Traffic_Calming), ('Traffic Signal', r.Traffic_Signal)
) v (Feature, Flag)
WHERE v.Flag = 1
GROUP BY v.Feature
ORDER BY Accidents DESC;
GO


-- Q13. Temperature bands vs accident volume and severity
SELECT
    b.[Temperature Band],
    COUNT_BIG(*)                                                        AS Accidents,
    CAST(AVG(CAST(f.Severity AS DECIMAL(4,2))) AS DECIMAL(4,2))         AS [Avg Severity]
FROM dbo.[Fact Accidents] f
CROSS APPLY (SELECT CASE
    WHEN f.[Temperature(F)] IS NULL THEN '6. Unknown'
    WHEN f.[Temperature(F)] <  32   THEN '1. Freezing (< 32°F)'
    WHEN f.[Temperature(F)] <  50   THEN '2. Cold (32–49°F)'
    WHEN f.[Temperature(F)] <  70   THEN '3. Mild (50–69°F)'
    WHEN f.[Temperature(F)] <  90   THEN '4. Warm (70–89°F)'
    ELSE                                 '5. Hot (90°F+)' END) b ([Temperature Band])
GROUP BY b.[Temperature Band]
ORDER BY b.[Temperature Band];
GO


-- Q14. Most dangerous states: highest share of severe accidents (min. 10,000 accidents)
SELECT TOP (10)
    l.State,
    COUNT_BIG(*)                                                        AS Accidents,
    SUM(CASE WHEN f.Severity = 4 THEN 1 ELSE 0 END)                     AS [Severe Accidents],
    CAST(100.0 * SUM(CASE WHEN f.Severity = 4 THEN 1 ELSE 0 END)
               / COUNT(*) AS DECIMAL(5,2))                              AS [% Severe]
FROM dbo.[Fact Accidents] f
JOIN dbo.[Dim Location] l ON l.[Location Key] = f.[Location Key]
GROUP BY l.State
HAVING COUNT_BIG(*) >= 10000
ORDER BY [% Severe] DESC;
GO


-- Q15. Average traffic impact (duration and distance) by severity
SELECT
    s.Severity,
    s.[Severity Label],
    COUNT_BIG(*)                                                        AS Accidents,
    AVG(CAST(f.[Duration (min)] AS BIGINT))                                           AS [Avg Duration (min)],
    CAST(AVG(f.[Distance(mi)]) AS DECIMAL(6,3))                         AS [Avg Distance (mi)]
FROM dbo.[Fact Accidents] f
JOIN dbo.[Dim Severity] s ON s.Severity = f.Severity
GROUP BY s.Severity, s.[Severity Label]
ORDER BY s.Severity;
GO
