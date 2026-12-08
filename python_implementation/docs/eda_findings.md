# Exploratory data analysis

Implemented by `python -m us_accidents.cli eda`. Input: `data/processed/us_accidents_clean.parquet` (produced by Milestone 3). Output: tables in `reports/eda/tables/`, figures in `reports/figures/`, and the reports listed below. Every number in this project's EDA is computed by that command from the processed file. No figure or count in this document is copied from the reference notebooks, which describe older versions of the dataset.

## Where the verified results are

| File | Content |
|---|---|
| `reports/eda/verified_insights.md` and `.csv` | Each insight with its statement, evidence table, figure, denominator and calculation |
| `reports/eda/eda_report.md` | Interpretation rules, all insights, key tables, figure list |
| `reports/eda/eda_summary.json` | Run metadata, insight ids, figure files, table names |
| `reports/eda/tables/*.csv` | All 42 result tables |
| `reports/eda/figure_index.csv` | Figure file, title, text description, source table |
| `reports/figures/*.png` | 25 figures |

This file describes method and coverage. Confirmed findings from the full run are added to `verified_insights.md` automatically on every run and are summarised here after the full-data results have been reviewed.

## Interpretation rules

- Counts are recorded accident counts. No exposure data (traffic volume, population, road length) is used, so no rate is calculated.
- Severity is the reported impact on traffic. It is not injury severity and not fatality, and nothing in this analysis measures danger to people.
- A state, city, hour or condition with more records is not more dangerous. The share of records in severity classes 3 and 4 compares groups of records only.
- Differences between years, sources and states can come from collection and coverage changes. First and last calendar years are partial and are excluded from ranges and seasonal comparisons.
- Association and correlation describe the data and do not show cause.
- Duration, distance and end coordinates are known only after the event. They are analysed descriptively and stay out of the early-report model (Milestone 5 records the policy).
- Groups with fewer than 10,000 records are not used to name a highest or lowest group.

## Coverage of the required EDA topics

| # | Required topic | Tables | Figures |
|---|---|---|---|
| 1 | Overview, coverage | `overview` | 02 |
| 2 | Missingness, unknowns, quality flags | `missing_by_year`, `weather_numeric_summary`, `end_coordinates_by_year_source`, `zero_distance_by_year_source`, `same_event_severity` | 19, 20, 25 |
| 3 | Severity overall, by year, source, state | `severity_overall`, `by_year`, `by_source`, `by_state` | 01, 03, 04, 09 |
| 4 | Counts by year, month, weekday, hour, time of day | `by_year`, `by_month`, `by_year_month`, `by_quarter`, `by_weekday`, `by_hour`, `by_hour_weekend`, `by_time_of_day` | 02, 06, 07, 08 |
| 5 | City, state, county, street, timezone | `by_state`, `state_by_year`, `by_county_top30`, `by_city_top50`, `by_street_top30`, `city_concentration`, `by_timezone` | 09, 10, 23 |
| 6 | Weather conditions and numeric weather | `by_weather_bucket`, `by_weather_condition_top30`, `by_wind_bucket`, `weather_numeric_summary`, `weather_histograms`, `weather_band_severity` | 11, 12, 13, 14 |
| 7 | Road and infrastructure indicators, lighting | `road_feature_severity`, `by_road_feature_count`, `lighting_severity` | 15, 16 |
| 8 | Coordinate coverage and geography | `geo_grid`, `end_coordinates_by_year_source`, `by_state` | 17, 20 |
| 9 | Duration (descriptive) and distance | `duration_by_severity`, `duration_band_severity`, `distance_by_severity`, `distance_band_severity` | 18, 19 |
| 10 | Relationships between features | `severity_association`, `numeric_correlation` | 21, 22 |
| 11 | Comparison across years and sources | `by_year_source`, `hour_by_source`, `weather_bucket_by_year`, `missing_by_year`, `same_event_by_year_source` | 04, 05, 24, 25 |
| 12 | Verified insights tied to a table and chart | `verified_insights.csv` | all |

## Methods

- Tables are computed in DuckDB directly on the Parquet file; only aggregates are loaded into Python.
- Severity mix columns: counts, percentages of classes 1 to 4, and `severity_3_4_pct` (share of records in classes 3 and 4).
- Fixed measurement bands (temperature, humidity, visibility, wind speed, precipitation, duration, distance) are defined in `eda/queries.py`; missing values form their own `Missing` band.
- Histograms collect values beyond the plotted range in the first and last bin.
- Association: bias-corrected Cramer's V (Bergsma) between `Severity` and each categorical variable, from the category-by-severity contingency table. Variables that describe how a record was produced (`Source`, `Year`, `End_Coordinates_Missing`, `Flag_Same_Event_Other_ID`) have role `collection_process`; a high value for them indicates data-collection effects, not accident characteristics.
- Correlation: Pearson, computed pairwise with DuckDB `corr()`. It measures linear association only and is sensitive to extreme values.
- Geography: start coordinates are aggregated into 0.25 degree cells. Raw points are never drawn.
- Weather buckets and wind buckets are the Milestone 3 definitions.

## Questions carried forward to later milestones

- Whether records flagged `Flag_Same_Event_Other_ID` are excluded from training (Milestone 5).
- Whether `Source` is excluded or tested as a labelled experiment (Milestones 5 to 7).
- How to split chronologically given source coverage periods and the yearly change in the severity mix (Milestone 5).
