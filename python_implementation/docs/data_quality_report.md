# Data quality audit

This document describes how the audit works and how to read its outputs. Measured results are produced by running `python -m us_accidents.cli audit` on the local raw CSV and are written to `reports/data_quality/audit/`.

## Principles

- The raw CSV is only read. It is parsed with every column as text, so each check reports what is physically in the file.
- Nulls, blank strings, `Unknown`, other sentinel strings, `Other` and zeros are counted separately. None of them is corrected or removed in this milestone.
- Numeric rules are review thresholds, not deletion rules. Cleaning decisions are made in Milestone 3 and documented in `docs/cleaning_decisions.md`.
- No Parquet file is used. Everything is derived from the raw CSV.

## Finding statuses

| Status | Meaning |
|---|---|
| fail | A structural problem that must be resolved by a documented rule before modelling |
| warn | A deviation that needs a documented decision |
| info | A fact that affects interpretation |
| pass | The check found nothing |

## Checks

| Area | Check | Status rule |
|---|---|---|
| schema | The 46 raw columns are present; unexpected columns are listed | fail if an expected column is absent |
| types | Numeric, Boolean and timestamp columns parse as their expected type | fail for any non-conforming value |
| severity | Values are 1-4, all four classes are present, class shares | fail for invalid values or an absent class; info for a class below 1% |
| identifiers | `ID` has no nulls | fail for nulls |
| duplicates | Duplicate IDs split into identical and conflicting groups, with the columns that differ; exact duplicate rows; rows sharing Start_Time, Start_Lat, Start_Lng, End_Time and Description under different IDs, including across sources | warn for identical groups and same-event rows; fail for conflicting groups |
| coordinates | Null, out-of-range, (0, 0) and outside-United-States-bounding-box counts for start and end points; per-state extents | fail for null start or invalid range; warn for (0, 0) and outside the box; info for null end points |
| timestamps | End before start, equal to start, duration quantiles, duration over 1, 7 and 30 days, start outside 2016-2023, Weather_Timestamp lag relative to Start_Time, timestamp shapes | warn for end before start, duration over 7 days, outside the window; info for the rest |
| numeric_ranges | Counts below and above review thresholds, five highest and lowest values per column, zero-distance share overall, by source and by year | warn when a count is above zero; warn when zero distance is 10% or more |
| missing | Missing total per column; missing share by year, source, state and severity | warn at 5% or more; info below |
| categories | All values of low-cardinality columns with rare values (fewer than 100 records), case and whitespace variants, value shapes for ID, Zipcode, Airport_Code, State, Country and timestamps | warn for normalization variants and non-two-letter State shapes; info for rare values |
| text_hygiene | Leading or trailing whitespace, double spaces, non-ASCII characters (Description excluded) | warn for padded values; info for the rest |
| coverage | Records by year and source, coverage by source and by state | descriptive |

## Review thresholds

| Column | Minimum | Maximum |
|---|---|---|
| Distance(mi) | 0 | 500 |
| Temperature(F) | -100 | 140 |
| Wind_Chill(F) | -100 | 140 |
| Humidity(%) | 0 | 100 |
| Pressure(in) | 20 | 35 |
| Visibility(mi) | 0 | 100 |
| Wind_Speed(mph) | 0 | 150 |
| Precipitation(in) | 0 | 20 |

Coordinate bounds: latitude -90 to 90, longitude -180 to 180; broad United States box: latitude 17 to 72, longitude -180 to -60.

## Interpretation rules

- Counts are recorded accident records. A column with many missing values is a data-availability fact, not evidence about accident risk.
- A duplicate ID is not removed until the authoritative record is chosen by a documented rule.
- Differences by source and year are data-collection facts that must be understood before `Source` or time trends are used in a model.

## Resource use

- A full CSV audit parses the file once into a temporary DuckDB cache in `data/interim/` and deletes it at the end unless `--keep-cache` is used.
- Progress and elapsed time per check are printed to the terminal.
