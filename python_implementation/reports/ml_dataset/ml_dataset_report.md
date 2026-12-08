# ML dataset and split report

- Generated (UTC): 2026-12-04T07:44:53+00:00
- Input: data/processed/us_accidents_clean.parquet
- ML dataset: data/processed/ml/ml_dataset.parquet
- Records: 7728394
- Training period: before 2021-01-01
- Validation period: 2021-01-01 up to but not including 2022-01-01
- Test period: 2022-01-01 and later
- Findings by status: {'pass': 14, 'info': 0, 'warn': 4, 'fail': 0}
- Elapsed seconds: 10.3

Severity is the reported traffic impact. It is not injury or fatality severity. Records are accidents only, so nothing here predicts whether an accident will occur.

## Checks needing attention

| check | status | observed | expected |
| --- | --- | --- | --- |
| class_support_validation | warn | class 1: 151 | each class at least 1000 |
| class_source_dependence_train | warn | class 1: 96.1% from Source1 | below 95% from one source |
| class_source_dependence_validation | warn | class 3: 97.6% from Source2 | below 95% from one source |
| class_source_dependence_test | warn | class 3: 95.2% from Source2; class 4: 97.2% from Source1 | below 95% from one source |

## Split summary

| split | records | first_start | last_start | severity_1 | severity_2 | severity_3 | severity_4 | severity_3_4_pct | same_event_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| train | 4155556 | 2016-01-14 20:18:33 | 2020-12-31 23:59:31 | 29340 | 2929435 | 1073295 | 123486 | 28.7995 | 4.1923 |
| validation | 1563753 | 2021-01-01 00:00:00 | 2021-12-31 23:58:36 | 151 | 1384628 | 148085 | 30889 | 11.4452 | 4.0503 |
| test | 2009085 | 2022-01-01 00:02:00 | 2023-03-31 23:30:00 | 37875 | 1842918 | 77957 | 50335 | 6.3856 | 5.0202 |

## Class counts by split and source

| split | source | records | severity_1 | severity_2 | severity_3 | severity_4 |
| --- | --- | --- | --- | --- | --- | --- |
| train | Source1 | 1439061 | 28206 | 1135172 | 161528 | 114155 |
| train | Source2 | 2654480 | 1117 | 1755763 | 888329 | 9271 |
| train | Source3 | 62015 | 17 | 38500 | 23438 | 60 |
| validation | Source1 | 1113668 | 0 | 1086445 | 0 | 27223 |
| validation | Source2 | 431482 | 141 | 283211 | 144512 | 3618 |
| validation | Source3 | 18603 | 10 | 14972 | 3573 | 48 |
| test | Source1 | 1772903 | 0 | 1723996 | 0 | 48907 |
| test | Source2 | 219411 | 33802 | 110004 | 74221 | 1384 |
| test | Source3 | 16771 | 4073 | 8918 | 3736 | 44 |

## Selected cutoff against candidate cutoffs

| split | records | severity_1 | severity_2 | severity_3 | severity_4 | min_class_records | classes_below_minimum |
| --- | --- | --- | --- | --- | --- | --- | --- |
| train | 4155556 | 29340 | 2929435 | 1073295 | 123486 | 29340 |  |
| validation | 1563753 | 151 | 1384628 | 148085 | 30889 | 151 | 1 |
| test | 2009085 | 37875 | 1842918 | 77957 | 50335 | 37875 |  |

All candidate cutoffs are in `tables/candidate_cutoffs.csv`.

## Source and year proxy screen

Features at or above 0.3 association with Source or Year in the training split: 4 of 46.

| feature | kind | group | vs_source | vs_year | vs_severity | missingness_vs_source | missingness_vs_year | review_reasons |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| State_City | high_cardinality | geo_key | 0.2833 | 0.1961 | 0.3457 | 0 | 0 |  |
| State_County | high_cardinality | geo_key | 0.2744 | 0.1819 | 0.2949 | 0 | 0 |  |
| State | categorical | location | 0.2344 | 0.1399 | 0.162 | 0 | 0 |  |
| Wind_Chill_Missing | boolean | collection_process | 0.2174 | 0.7632 | 0.1324 | 0 | 0 | year_proxy |
| Precipitation_Missing | boolean | collection_process | 0.2141 | 0.759 | 0.1266 | 0 | 0 | year_proxy |
| Junction | boolean | road | 0.1547 | 0.0376 | 0.0608 | 0 | 0 |  |
| Timezone | categorical | location | 0.1532 | 0.0616 | 0.07 | 0 | 0 |  |
| Time_Of_Day | categorical | time | 0.1436 | 0.0971 | 0.0451 | 0 | 0 |  |
| Traffic_Signal | boolean | road | 0.1309 | 0.0322 | 0.194 | 0 | 0 |  |
| Civil_Twilight | categorical | lighting | 0.1068 | 0.106 | 0.0393 | 0 | 0 |  |
| Sunrise_Sunset | categorical | lighting | 0.0918 | 0.0959 | 0.036 | 0 | 0 |  |
| IsWeekend | boolean | time | 0.0917 | 0.0957 | 0.0872 | 0 | 0 |  |
| Crossing | boolean | road | 0.0874 | 0.0175 | 0.1701 | 0 | 0 |  |
| Wind_Speed_Missing | boolean | collection_process | 0.0633 | 0.2279 | 0.0476 | 0 | 0 |  |
| Weather_Bucket | categorical | weather | 0.0478 | 0.0716 | 0.0387 | 0 | 0 |  |

## Test categories never seen in training

| feature | non_null_rows | unseen_rows | unseen_categories | unseen_row_pct |
| --- | --- | --- | --- | --- |
| State_City | 2009018 | 8945 | 1591 | 0.4452 |
| State_County | 2009085 | 1424 | 113 | 0.0709 |
| Time_Of_Day | 2009085 | 0 | 0 | 0 |
| State | 2009085 | 0 | 0 | 0 |
| Timezone | 2007143 | 0 | 0 | 0 |
| Weather_Bucket | 2009085 | 0 | 0 | 0 |
| Wind_Dir_Bucket | 2009085 | 0 | 0 | 0 |
| Civil_Twilight | 1992514 | 0 | 0 | 0 |
| Sunrise_Sunset | 1992514 | 0 | 0 | 0 |

## Files

- `ml_dataset_summary.json`: machine-readable summary and validation checks
- `validation_checks.csv`: every check with status
- `feature_policy.csv`: role and reason for every column
- `tables/`: coverage, drift and proxy tables
