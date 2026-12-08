# Cleaning decisions

Implemented by `python -m us_accidents.cli clean`. Input: the raw CSV only (`US_ACCIDENTS_RAW_CSV`). Output: `data/processed/us_accidents_clean.parquet` plus reports in `reports/cleaning/`. The raw CSV is read, never written. No Parquet file is used as input.

Every rule below is measured on each run: `row_accounting.csv` lists rows removed per rule with the removed severity mix, `value_corrections.csv` counts every value that was changed, and `feature_validation.csv` recomputes derived fields independently from the output file.

## Principles

- Unavailable is not false and not zero. Text placeholders become null; unparsable Boolean values become null; nothing is imputed.
- Rows are removed only for structural invalidity. Suspicious but possible values are kept and flagged.
- No statistic is computed from the full dataset (no medians, modes, scalers, frequency or target encodings). Imputation and encoding are fitted on training data only in Milestone 6.
- Post-event fields (`End_Time`, `End_Lat`, `End_Lng`, `Distance(mi)`, `Duration_min`) stay in the processed file as descriptive data. They are excluded from the early-report model by the feature policy in Milestone 5.

## Row filters (applied in this order; a row is counted under the first rule it fails)

| # | Rule | Reason |
|---|---|---|
| 1 | `invalid_severity`: `Severity` is not 1, 2, 3 or 4 | The target must be one of four classes |
| 2 | `missing_id` | A record without an identifier cannot be traced |
| 3 | `unparsable_start_time` | Start_Time drives every calendar feature and the chronological split |
| 4 | `start_time_outside_dataset_window`: before 2016-01-01 or from 2024-01-01 | Dataset coverage is 2016-2023 |
| 5 | `missing_start_coordinates` | Location is required |
| 6 | `invalid_start_coordinates`: outside the valid latitude/longitude range or exactly (0, 0) | Not a real location |
| 7 | `start_coordinates_outside_united_states`: outside latitude 17 to 72, longitude -180 to -60 | Cannot be a US record |
| 8 | `exact_duplicate_row`: identical in every cleaned column to an earlier row with the same ID; one copy is kept | Identical copies add no information |

## Duplicates that are kept and flagged

| Flag | Meaning |
|---|---|
| `Flag_Duplicate_ID_Conflict` | The ID still occurs more than once after exact duplicates are removed, and the rows differ. All rows are kept because no rule can establish which record is authoritative |
| `Flag_Same_Event_Other_ID` | Different IDs share Start_Time, Start_Lat, Start_Lng, End_Time and Description (compared by a 64-bit hash). Possible cross-source duplication; all rows kept |

The counts are in `cleaning_summary.json` and `flag_counts.csv`. Whether flagged rows are excluded from training is decided in Milestone 5 from these counts.

## Value rules

| Area | Rule |
|---|---|
| Text | Leading and trailing whitespace removed, internal whitespace runs collapsed to one space, empty text becomes null |
| Placeholder text | `Unknown`, `N/A`, `None`, `NaN`, `null`, `-`, `--`, `?`, `undefined`, `not available` (any case) become null in `State`, `Country`, `Timezone`, `Airport_Code`, `Weather_Condition`, `Wind_Direction` and the lighting columns. `Street`, `City`, `County`, `Source`, `ID` and `Description` only lose whitespace |
| Weather placeholder | `N/A Precipitation` in `Weather_Condition` also becomes null. It states that precipitation data is unavailable, not that it rained, and the keyword rules would otherwise put it in the Rain bucket (3,252 rows in the real file) |
| Case | `State`, `Country` and `Airport_Code` are upper-cased |
| Zipcode | First five digits when the value starts with five digits (ZIP+4 truncated), otherwise null |
| Lighting columns | `Sunrise_Sunset`, `Civil_Twilight`, `Nautical_Twilight`, `Astronomical_Twilight` accept `Day` and `Night` (any case); anything else is null |
| Boolean road columns | `True` and `False` (any case) only. Anything else is null and counted as unavailable, never converted to `False` |
| Timestamps | The first 19 characters are parsed as `YYYY-MM-DD HH:MM:SS`; fractional seconds are dropped. Unparsable values become null |
| End coordinates | End_Lat and End_Lng are kept only as a valid pair (in range and not (0, 0)); otherwise both become null |
| Numeric hard bounds | Values outside these bounds are set to null and counted. The row is kept |

| Column | Allowed range |
|---|---|
| Distance(mi) | 0 and above |
| Temperature(F), Wind_Chill(F) | -100 to 140 |
| Humidity(%) | 0 to 100 |
| Pressure(in) | 20 to 35 |
| Visibility(mi) | 0 to 200 |
| Wind_Speed(mph) | 0 to 250 |
| Precipitation(in) | 0 to 50 |

The bounds mark physically impossible readings (for example humidity above 100 percent). Unusual but possible values such as 140 miles of visibility are kept. Zero `Distance(mi)` is kept unchanged; its meaning by source and year is reported by the audit and examined in Milestone 4.

## Derived features

| Feature | Definition |
|---|---|
| `Year`, `Month`, `Day`, `Hour`, `Quarter`, `Month_Name`, `Day_Name` | From `Start_Time` |
| `DayOfWeek` | 0 = Monday ... 6 = Sunday |
| `IsWeekend` | `DayOfWeek` 5 or 6 |
| `Time_Of_Day` | Night 00-05, Morning 06-11, Afternoon 12-17, Evening 18-23 |
| `Hour_Sin`, `Hour_Cos`, `DayOfWeek_Sin`, `DayOfWeek_Cos`, `Month_Sin`, `Month_Cos` | Cyclical encodings of hour, weekday and month |
| `Duration_min` | Minutes from `Start_Time` to `End_Time`, rounded to 2 decimals; null when `End_Time` is missing or earlier than `Start_Time`. Descriptive only, post-event |
| `Weather_Age_Min` | Minutes from `Weather_Timestamp` to `Start_Time`, rounded to 1 decimal; negative when the weather reading is later than the start; null when there is no weather timestamp |
| `Wind_Direction` | Normalized code: the 16-point compass, `VAR` (variable) or `CALM`. `North`, `South`, `East`, `West` become `N`, `S`, `E`, `W`; `VAR` and `Variable` become `VAR` |
| `Wind_Dir_Bucket` | North (N, NNE, NNW), Northeast (NE), East (E, ENE, ESE), Southeast (SE), South (S, SSE, SSW), Southwest (SW), West (W, WNW, WSW), Northwest (NW), Variable, Calm, and `Unavailable` when the direction is null |
| `Weather_Bucket` | First matching rule in this order: Thunderstorm, Tornado, Ice and hail, Snow, Rain, Fog and haze, Windy, Cloudy, Clear. Unmatched conditions are `Other`. A null condition is `Unavailable`, which is kept separate from `Other` |
| `Road_Feature_Count` | Number of the 13 Boolean road columns that are `True` (unknown values count as not counted) |
| `Road_Feature_Unknown_Count` | Number of the 13 Boolean road columns that are null |

Weather bucket keywords: Thunderstorm (thunder, t-storm); Tornado (tornado, funnel); Ice and hail (hail, ice pellet, sleet, freezing, wintry); Snow (snow); Rain (rain, drizzle, shower, precipitation); Fog and haze (fog, mist, haze, smoke, dust, sand, volcanic ash); Windy (wind, squall); Cloudy (cloud, overcast); Clear (clear, fair, sunny). Because of the order, `Snow and Sleet` is `Ice and hail` and `Fair / Windy` is `Windy`. The full mapping with record counts is in `weather_condition_mapping.csv`; conditions that land in `Other` are listed in `cleaning_report.md`.

## Missingness indicators

`Temperature_Missing`, `Wind_Chill_Missing`, `Humidity_Missing`, `Pressure_Missing`, `Visibility_Missing`, `Wind_Speed_Missing`, `Precipitation_Missing`, `Weather_Condition_Missing`, `Wind_Direction_Missing`, `Sunrise_Sunset_Missing`, `Weather_Timestamp_Missing` and `End_Coordinates_Missing` are true when the final value is null, whether it was null in the raw file or set to null by a rule above. They let a model use data availability as a signal without imputed values hiding it.

## Columns not carried over

| Column | Reason |
|---|---|
| `Description` | Free text written after the report; it can describe the outcome. Used only to detect same-event duplicates |
| `Severity_Label` | Does not exist in the raw CSV and is not created; it would duplicate the target |

## Validation checks run on the output file

Row count equals the accounting; Severity is 1-4; Start_Time is inside 2016-2023; start and end coordinates are valid; calendar fields match an independent recomputation; Time_Of_Day matches Hour; cyclical features lie on the unit circle; Duration_min matches the timestamps; road counts match the Boolean columns; no value outside the hard bounds; no placeholder or padded text; wind and weather categories are in the allowed sets and `Unavailable` appears exactly when the source value is null; missing indicators agree with the values; `Description` is absent.

Any failed check makes the command exit with status 1.
