# US Accidents Analysis – SQL Server implementation

SQL implementation of the Power BI model in `Final_Project.pbix`, following
`Modeling and DAX Documentation.docx` (star schema and relationships).

The data is **not cleaned again in SQL**. Cleaning was done once in Power Query
(see `Power Query Documentation.docx`). The cleaned tables are exported from the .pbix
and loaded into SQL Server as they are.

## Step 0 – export the cleaned tables from Power BI (DAX Studio)

1. Open `Final_Project.pbix` in Power BI Desktop.
2. Open DAX Studio and connect to the open report.
3. **Advanced → Export Data → SQL Tables**: server `.`, database `US_Accidents`, schema `stg`,
   tick *Recreate tables*.
4. Export `Fact Accidents` and the 8 other tables (7 Dim tables + `Metric Selector`).

Run `01_create_database.sql` before the export so the database and `stg` schema exist.

## Run order (SSMS or sqlcmd, SQL Server 2017+)

| # | Script | Power BI equivalent |
|---|--------|---------------------|
| 01 | `01_create_database.sql` | – |
| – | DAX Studio export (Step 0) | Cleaned tables from Power Query |
| 02 | `02_load_cleaned_export.sql` | Checks that all exported tables are there |
| 03 | `03_star_schema_ddl.sql` | Model: Fact Accidents, 7 Dim tables, Metric Selector, 7 relationships |
| 04 | `04_populate_star_schema.sql` | Close & Apply (copies the export into the model + row-count check) |
| 05 | `05_verification.sql` | INFO.VIEW.RELATIONSHIPS() + verification table |
| 06 | `06_presentation_queries.sql` | Report visuals: 15 business questions (KPIs, trends, top N, weather, road features) |

## Same model as Power BI

Table and column names, keys and relationships are the same as in the .pbix model
(`[Fact Accidents]`, `[Dim Location]`, `[Location Key]`, `[Distance(mi)]`, `[Duration (min)]`, ...).
The 7 relationships are foreign keys from `Fact Accidents` to each dimension.

Only differences, because SQL works differently:
- `Duration (min)` and `Start Hour` are stored columns filled during the load
  (a columnstore index cannot contain computed columns).
- Sort-by-column, data categories, summarization and hierarchies are report settings with no
  SQL equivalent.
