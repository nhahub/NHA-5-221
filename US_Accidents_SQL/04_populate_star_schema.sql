USE US_Accidents;
GO

INSERT INTO dbo.[Dim Date] ([Date], [Day], [Month Name], [Month Number], [Quarter],
                            [Weekday Name], [Weekday Number], [Year])
SELECT CAST([Date] AS DATE), [Day], [Month Name], [Month Number], [Quarter],
       [Weekday Name], [Weekday Number], [Year]
FROM stg.[Dim Date];
GO

INSERT INTO dbo.[Dim Light] ([Light Key], Astronomical_Twilight, Civil_Twilight, Nautical_Twilight, Sunrise_Sunset)
SELECT [Light Key], Astronomical_Twilight, Civil_Twilight, Nautical_Twilight, Sunrise_Sunset
FROM stg.[Dim Light];
GO

INSERT INTO dbo.[Dim Location] ([Location Key], Airport_Code, City, County, State, Timezone, Zipcode)
SELECT [Location Key], Airport_Code, City, County, State, Timezone,
       CASE WHEN z.zip NOT LIKE '%[^0-9]%' AND LEN(z.zip) < 5 THEN RIGHT('00000' + z.zip, 5) ELSE z.zip END
FROM stg.[Dim Location]
CROSS APPLY (SELECT CONVERT(VARCHAR(10), Zipcode) AS zip) z;
GO

INSERT INTO dbo.[Dim Road Features] ([Road Key], Amenity, Bump, Crossing, Give_Way, Junction, No_Exit,
                                     Railway, Roundabout, Station, Stop, Traffic_Calming, Traffic_Signal)
SELECT [Road Key],
       CAST(Amenity AS BIT), CAST(Bump AS BIT), CAST(Crossing AS BIT), CAST(Give_Way AS BIT),
       CAST(Junction AS BIT), CAST(No_Exit AS BIT), CAST(Railway AS BIT), CAST(Roundabout AS BIT),
       CAST(Station AS BIT), CAST(Stop AS BIT), CAST(Traffic_Calming AS BIT), CAST(Traffic_Signal AS BIT)
FROM stg.[Dim Road Features];
GO

INSERT INTO dbo.[Dim Severity] (Severity, [Severity Label])
SELECT Severity, [Severity Label]
FROM stg.[Dim Severity];
GO

INSERT INTO dbo.[Dim Weather] (Weather_Condition, [Weather Group])
SELECT Weather_Condition, [Weather Group]
FROM stg.[Dim Weather];
GO

INSERT INTO dbo.[Dim Wind Direction] (Wind_Direction)
SELECT Wind_Direction
FROM stg.[Dim Wind Direction];
GO

INSERT INTO dbo.[Metric Selector] (Metric, [Metric Order])
SELECT Metric, [Metric Order]
FROM stg.[Metric Selector];
GO

INSERT INTO dbo.[Fact Accidents] WITH (TABLOCK)
(
    ID, Source, Severity, Start_Time, End_Time, Start_Lat, Start_Lng, [Distance(mi)],
    Weather_Timestamp, [Temperature(F)], [Humidity(%)], [Pressure(in)], [Visibility(mi)],
    Wind_Direction, [Precipitation(in)], Weather_Condition, [Wind Speed (mph)],
    [Location Key], [Road Key], [Light Key], [Start Date],
    [Duration (min)], [Start Hour]
)
SELECT
    f.ID, f.Source, f.Severity,
    CAST(f.Start_Time AS DATETIME2(0)), CAST(f.End_Time AS DATETIME2(0)),
    CAST(f.Start_Lat           AS DECIMAL(9,6)),
    CAST(f.Start_Lng           AS DECIMAL(9,6)),
    CAST(f.[Distance(mi)]      AS DECIMAL(9,4)),
    CAST(f.Weather_Timestamp   AS DATETIME2(0)),
    CAST(f.[Temperature(F)]    AS DECIMAL(6,1)),
    CAST(f.[Humidity(%)]       AS DECIMAL(5,1)),
    CAST(f.[Pressure(in)]      AS DECIMAL(5,2)),
    CAST(f.[Visibility(mi)]    AS DECIMAL(6,2)),
    f.Wind_Direction,
    CAST(f.[Precipitation(in)] AS DECIMAL(6,2)),
    f.Weather_Condition,
    CAST(f.[Wind Speed (mph)]  AS DECIMAL(6,1)),
    f.[Location Key], f.[Road Key], f.[Light Key],
    CAST(f.[Start Date] AS DATE),
    DATEDIFF(MINUTE, f.Start_Time, f.End_Time),
    DATEPART(HOUR, f.Start_Time)
FROM stg.[Fact Accidents] AS f;
GO

SELECT x.Table_Name, x.Exported_Rows, x.Loaded_Rows, x.Exported_Rows - x.Loaded_Rows AS Difference
FROM (VALUES
    ('Fact Accidents',     (SELECT COUNT_BIG(*) FROM stg.[Fact Accidents]),     (SELECT COUNT_BIG(*) FROM dbo.[Fact Accidents])),
    ('Dim Date',           (SELECT COUNT_BIG(*) FROM stg.[Dim Date]),           (SELECT COUNT_BIG(*) FROM dbo.[Dim Date])),
    ('Dim Light',          (SELECT COUNT_BIG(*) FROM stg.[Dim Light]),          (SELECT COUNT_BIG(*) FROM dbo.[Dim Light])),
    ('Dim Location',       (SELECT COUNT_BIG(*) FROM stg.[Dim Location]),       (SELECT COUNT_BIG(*) FROM dbo.[Dim Location])),
    ('Dim Road Features',  (SELECT COUNT_BIG(*) FROM stg.[Dim Road Features]),  (SELECT COUNT_BIG(*) FROM dbo.[Dim Road Features])),
    ('Dim Severity',       (SELECT COUNT_BIG(*) FROM stg.[Dim Severity]),       (SELECT COUNT_BIG(*) FROM dbo.[Dim Severity])),
    ('Dim Weather',        (SELECT COUNT_BIG(*) FROM stg.[Dim Weather]),        (SELECT COUNT_BIG(*) FROM dbo.[Dim Weather])),
    ('Dim Wind Direction', (SELECT COUNT_BIG(*) FROM stg.[Dim Wind Direction]), (SELECT COUNT_BIG(*) FROM dbo.[Dim Wind Direction])),
    ('Metric Selector',    (SELECT COUNT_BIG(*) FROM stg.[Metric Selector]),    (SELECT COUNT_BIG(*) FROM dbo.[Metric Selector]))
) x (Table_Name, Exported_Rows, Loaded_Rows);
GO
