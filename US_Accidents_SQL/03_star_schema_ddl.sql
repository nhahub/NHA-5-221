USE US_Accidents;
GO

DROP PROCEDURE IF EXISTS dbo.usp_Key_Measures, dbo.usp_Selected_Metric;
DROP VIEW  IF EXISTS dbo.vw_Accidents;
DROP TABLE IF EXISTS dbo.[Fact Accidents];
DROP TABLE IF EXISTS dbo.[Dim Date], dbo.[Dim Severity], dbo.[Dim Weather], dbo.[Dim Wind Direction],
                     dbo.[Dim Light], dbo.[Dim Road Features], dbo.[Dim Location], dbo.[Metric Selector];
GO

CREATE TABLE dbo.[Dim Date]
(
    [Date]            DATE         NOT NULL CONSTRAINT [PK_Dim Date] PRIMARY KEY,
    [Day]             INT          NOT NULL,
    [Month Name]      VARCHAR(10)  NOT NULL,
    [Month Number]    INT          NOT NULL,
    [Quarter]         VARCHAR(2)   NOT NULL,
    [Weekday Name]    VARCHAR(10)  NOT NULL,
    [Weekday Number]  INT          NOT NULL,
    [Year]            INT          NOT NULL
);

CREATE TABLE dbo.[Dim Light]
(
    [Light Key]             VARCHAR(50) NOT NULL CONSTRAINT [PK_Dim Light] PRIMARY KEY,
    Astronomical_Twilight   VARCHAR(10) NOT NULL,
    Civil_Twilight          VARCHAR(10) NOT NULL,
    Nautical_Twilight       VARCHAR(10) NOT NULL,
    Sunrise_Sunset          VARCHAR(10) NOT NULL
);

CREATE TABLE dbo.[Dim Location]
(
    [Location Key]  NVARCHAR(300)  NOT NULL CONSTRAINT [PK_Dim Location] PRIMARY KEY,
    Airport_Code    VARCHAR(10)    NOT NULL,
    City            NVARCHAR(100)  NOT NULL,
    County          NVARCHAR(100)  NOT NULL,
    State           VARCHAR(10)    NOT NULL,
    Timezone        VARCHAR(20)    NOT NULL,
    Zipcode         VARCHAR(10)    NOT NULL
);

CREATE TABLE dbo.[Dim Road Features]
(
    [Road Key]       CHAR(12) NOT NULL CONSTRAINT [PK_Dim Road Features] PRIMARY KEY,
    Amenity          BIT      NOT NULL,
    Bump             BIT      NOT NULL,
    Crossing         BIT      NOT NULL,
    Give_Way         BIT      NOT NULL,
    Junction         BIT      NOT NULL,
    No_Exit          BIT      NOT NULL,
    Railway          BIT      NOT NULL,
    Roundabout       BIT      NOT NULL,
    Station          BIT      NOT NULL,
    Stop             BIT      NOT NULL,
    Traffic_Calming  BIT      NOT NULL,
    Traffic_Signal   BIT      NOT NULL
);

CREATE TABLE dbo.[Dim Severity]
(
    Severity          INT          NOT NULL CONSTRAINT [PK_Dim Severity] PRIMARY KEY,
    [Severity Label]  VARCHAR(10)  NOT NULL
);

CREATE TABLE dbo.[Dim Weather]
(
    Weather_Condition  VARCHAR(100) NOT NULL CONSTRAINT [PK_Dim Weather] PRIMARY KEY,
    [Weather Group]    VARCHAR(30)  NOT NULL
);

CREATE TABLE dbo.[Dim Wind Direction]
(
    Wind_Direction  VARCHAR(10) NOT NULL CONSTRAINT [PK_Dim Wind Direction] PRIMARY KEY
);

CREATE TABLE dbo.[Metric Selector]
(
    Metric          VARCHAR(30) NOT NULL CONSTRAINT [PK_Metric Selector] PRIMARY KEY,
    [Metric Order]  INT         NOT NULL
);
GO

CREATE TABLE dbo.[Fact Accidents]
(
    ID                   VARCHAR(20)    NOT NULL,
    Source               VARCHAR(20)    NOT NULL,
    Severity             INT            NOT NULL,
    Start_Time           DATETIME2(0)   NOT NULL,
    End_Time             DATETIME2(0)   NOT NULL,
    Start_Lat            DECIMAL(9,6)   NOT NULL,
    Start_Lng            DECIMAL(9,6)   NOT NULL,
    [Distance(mi)]       DECIMAL(9,4)   NULL,
    Weather_Timestamp    DATETIME2(0)   NULL,
    [Temperature(F)]     DECIMAL(6,1)   NULL,
    [Humidity(%)]        DECIMAL(5,1)   NULL,
    [Pressure(in)]       DECIMAL(5,2)   NULL,
    [Visibility(mi)]     DECIMAL(6,2)   NULL,
    Wind_Direction       VARCHAR(10)    NOT NULL,
    [Precipitation(in)]  DECIMAL(6,2)   NULL,
    Weather_Condition    VARCHAR(100)   NOT NULL,
    [Wind Speed (mph)]   DECIMAL(6,1)   NULL,
    [Location Key]       NVARCHAR(300)  NOT NULL,
    [Road Key]           CHAR(12)       NOT NULL,
    [Light Key]          VARCHAR(50)    NOT NULL,
    [Start Date]         DATE           NOT NULL,

    [Duration (min)]     INT            NOT NULL,
    [Start Hour]         INT            NOT NULL,

    CONSTRAINT [PK_Fact Accidents] PRIMARY KEY NONCLUSTERED (ID),

    CONSTRAINT [FK_Fact Accidents_Dim Light]          FOREIGN KEY ([Light Key])        REFERENCES dbo.[Dim Light] ([Light Key]),
    CONSTRAINT [FK_Fact Accidents_Dim Location]       FOREIGN KEY ([Location Key])     REFERENCES dbo.[Dim Location] ([Location Key]),
    CONSTRAINT [FK_Fact Accidents_Dim Road Features]  FOREIGN KEY ([Road Key])         REFERENCES dbo.[Dim Road Features] ([Road Key]),
    CONSTRAINT [FK_Fact Accidents_Dim Severity]       FOREIGN KEY (Severity)           REFERENCES dbo.[Dim Severity] (Severity),
    CONSTRAINT [FK_Fact Accidents_Dim Date]           FOREIGN KEY ([Start Date])       REFERENCES dbo.[Dim Date] ([Date]),
    CONSTRAINT [FK_Fact Accidents_Dim Weather]        FOREIGN KEY (Weather_Condition)  REFERENCES dbo.[Dim Weather] (Weather_Condition),
    CONSTRAINT [FK_Fact Accidents_Dim Wind Direction] FOREIGN KEY (Wind_Direction)     REFERENCES dbo.[Dim Wind Direction] (Wind_Direction)
);
GO

CREATE CLUSTERED COLUMNSTORE INDEX [CCI_Fact Accidents] ON dbo.[Fact Accidents];
GO
