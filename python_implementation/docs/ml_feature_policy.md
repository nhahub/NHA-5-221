# ML dataset and feature policy

Milestone 5 of the US Accidents Intelligence Platform. This document fixes the prediction task, the target, the prediction moment, the features that may be used, the exclusions with reasons, and the chronological split. Milestone 6 must follow it without change. Any change is made here first.

## Task

- **Target:** the original four-class `Severity` (1, 2, 3, 4) from the US Accidents dataset (2016 to 2023).
- **Meaning:** reported impact on traffic. It is not injury, fatality or damage severity.
- **Scope:** the dataset contains accident records only. The model predicts the reported severity class of an accident that has already been recorded. It does not predict whether an accident will occur.
- **Prediction moment:** the early report. Only information available when the accident is first recorded may be used: the start time, the start position, the location names, the nearest weather reading at that time, the road annotations at the position and the lighting at that time.

## Evidence that shapes the policy

The values below come from the Milestone 4 results on the 7,728,394 cleaned records.

| Finding | Value | Consequence |
| --- | --- | --- |
| Class balance | class 1: 0.87%, class 2: 79.67%, class 3: 16.81%, class 4: 2.65% | Majority baseline, macro F1 and per-class metrics are mandatory. Accuracy is secondary. |
| Source share of class 4 | Source1 holds 93.0% of class 4 records | Class 4 is mostly a Source1 label. |
| Source share of class 3 | Source2 holds 85.2% of class 3 records | Class 3 is mostly a Source2 label. |
| Class 3 in Source1 from 2021 | 0 records in 2021, 2022 and 2023 | Source1 uses only classes 2 and 4 in its recent years. |
| Class 1 in Source1 | 28,206 records, all in 2020 | Class 1 is concentrated in a few source-year combinations. |
| Severity 3 and 4 share by year | 35.65% in 2018, 2.86% in 2023 | The label distribution drifts over time. A random split would hide this. |
| Association with Severity (Cramer's V) | End_Coordinates_Missing 0.407, Source 0.289, Year 0.186 | The strongest signals describe how records were collected, not the accident. |
| End coordinates | 100% missing for Source2 and Source3, 0% for Source1 | End_Coordinates_Missing identifies the source exactly. |

The label scale is not applied the same way by every source. A model can score well by recognising the source or the period instead of the traffic situation. The policy therefore removes collection-process variables from the default features and adds a measurement of how strongly each remaining feature tracks Source and Year.

## Feature sets

| Feature set | Content | Use |
| --- | --- | --- |
| `core` | Calendar, start location, weather, road annotations, lighting | Default model input |
| `core_plus_missingness` | `core` plus eight weather missing-value indicators and `Weather_Age_Min` | Ablation: does collection-process signal change the result |
| `core_plus_geo_keys` | `core` plus `State_County` and `State_City` | Extension: needs frequency encoding fitted on the training split only |
| `ablation_with_source` | `core` plus `meta_Source` | Experiment that quantifies the source effect. Never a production input. |
| `full_candidate` | Union of the candidate features | Content of the ML dataset file. Not a model input. |

The exact columns of each set are in `reports/ml_dataset/ml_dataset_summary.json` and `reports/ml_dataset/feature_policy.csv`. The source of truth in code is `src/us_accidents/ml/feature_policy.py`.

### Core features

- **Time (known from the start time):** `Hour_Sin`, `Hour_Cos`, `DayOfWeek_Sin`, `DayOfWeek_Cos`, `Month_Sin`, `Month_Cos`, `IsWeekend`, `Time_Of_Day`.
- **Location:** `Start_Lat`, `Start_Lng`, `State`, `Timezone`.
- **Weather at the start time:** `Temperature(F)`, `Wind_Chill(F)`, `Humidity(%)`, `Pressure(in)`, `Visibility(mi)`, `Wind_Speed(mph)`, `Precipitation(in)`, `Wind_Dir_Bucket`, `Weather_Bucket`.
- **Road annotations:** `Amenity`, `Bump`, `Crossing`, `Give_Way`, `Junction`, `No_Exit`, `Railway`, `Roundabout`, `Station`, `Stop`, `Traffic_Calming`, `Traffic_Signal`.
- **Lighting:** `Sunrise_Sunset`, `Civil_Twilight`.

Missing values stay null in the ML dataset. `Weather_Bucket` and `Wind_Dir_Bucket` carry an explicit `Unavailable` category. Imputers, encoders and scalers are fitted on the training split only in Milestone 6.

## Exclusions and reasons

| Column | Reason |
| --- | --- |
| `Severity` | Target, stored as `target_Severity`. |
| `End_Time`, `Duration_min`, `Flag_End_Before_Start` | Known only after the event ends. |
| `End_Lat`, `End_Lng`, `End_Coordinates_Missing` | Not proven available at report time. Missing for all of Source2 and Source3, so they identify the source. |
| `Distance(mi)` | Length of road affected, known after the event. Zero for 85% of Source2 and 93% of Source3, a source convention. |
| `ID` | Identifier. Kept only as `meta_ID` to prove that splits do not overlap. |
| `Source` | Collection proxy. Kept as `meta_Source` for evaluation and for the ablation experiment only. |
| `Year` | Time index. Test years are unseen at training time and the label scheme changes by year. Kept as `meta_Year`. |
| `Start_Time` | Split key. Kept as `meta_Start_Time`. Time of day and season enter through the cyclical features. |
| `Flag_Same_Event_Other_ID` | Computed from `End_Time` and the event key. Kept as `meta_Same_Event_Flag` to build a de-duplicated evaluation subset. |
| `Street`, `Zipcode`, `Airport_Code` | Very high cardinality. Location is covered by coordinates and the geo keys. |
| `City`, `County` | Names repeat across states. Used only inside `State_City` and `State_County`. |
| `Weather_Condition`, `Wind_Direction` | Raw values. The cleaned buckets replace them. |
| `Weather_Timestamp` | Raw timestamp. `Weather_Age_Min` carries the usable part. |
| `Month`, `Day`, `Hour`, `DayOfWeek`, `Quarter`, `Month_Name`, `Day_Name` | Redundant with the cyclical features or without stable signal. |
| `Nautical_Twilight`, `Astronomical_Twilight` | Near duplicates of `Civil_Twilight`. |
| `Road_Feature_Count` | Sum of the road annotations. |
| `Turning_Loop`, `Road_Feature_Unknown_Count`, `Flag_Duplicate_ID_Conflict`, `Country` | Constant in every record. |
| `Weather_Condition_Missing`, `Wind_Direction_Missing`, `Sunrise_Sunset_Missing` | Identical to a null or `Unavailable` value already present in a core feature. |

Every one of the 82 cleaned columns has exactly one entry in the policy. A column that is not in the policy is not used and is listed as uncataloged in the report. The leakage guard in `src/us_accidents/ml/leakage.py` blocks any excluded, metadata or target column, and any column name containing `Severity`, `End_`, `Duration` or `Distance`. Milestone 6 calls this guard before every fit.

## ML dataset file

`python -m us_accidents.ml` writes `data/processed/ml/ml_dataset.parquet`, sorted by start time, with these columns:

- `meta_ID`, `meta_Start_Time`, `meta_Year`, `meta_Source`, `meta_Same_Event_Flag`, `meta_Split`: metadata, never features.
- `target_Severity`: the target.
- The `full_candidate` features. Models select their columns through `feature_columns(<feature set>)`.

The file is derived from the cleaned Parquet produced by Milestone 3. The raw CSV is not read and is never modified. If `data/processed/us_accidents_clean.parquet` does not exist, run `python -m us_accidents.cli clean` first.

## Chronological split

| Split | Period |
| --- | --- |
| Train | before 2021-01-01 |
| Validation | 2021-01-01 up to but not including 2022-01-01 |
| Test | 2022-01-01 and later (to 2023-03-31) |

No record is shuffled across periods and no model sees a later period during fitting. The cutoffs are command-line options. The run reports the class counts of the chosen split next to six candidate cutoffs so that the choice can be reviewed against the data.

Expected class support, derived from the Milestone 4 table `by_year_source.csv` and confirmed by the report of the build:

| Class | Train | Validation | Test |
| --- | --- | --- | --- |
| 1 | 29,340 | 151 | 37,875 |
| 2 | 2,929,435 | 1,384,628 | 1,842,918 |
| 3 | 1,073,295 | 148,085 | 77,957 |
| 4 | 123,486 | 30,889 | 50,335 |

The build writes the exact numbers, measured on the ML dataset, to `reports/ml_dataset/tables/split_summary.csv`. The validation split has fewer than 1,000 class 1 records, so class 1 validation metrics are unreliable. Class 1 is judged on the test split and on cross-split stability. The build flags every class with fewer than 1,000 records in a split.

### Source dependence of the classes

In the test period class 3 and class 1 records come from Source2 and Source3 only, and class 4 records come almost entirely from Source1. Milestone 6 must therefore report every metric overall and by source. A model that separates class 3 from class 4 mainly by the source is not a traffic-severity model, and the per-source metrics will show it.

## Duplicate-event rows

338,409 records (4.38%) share their event key with a record that has a different ID. They are flagged with `Flag_Same_Event_Other_ID`, not removed.

- Training keeps these rows. Removing them would change the source and year mix unevenly because the flag rate is 22.7% for Source1 in 2020 and below 6% elsewhere.
- Validation and test metrics are reported on all rows and on the subset where the flag is false.
- The flag is never a model feature.

## Source and year proxy screen

For every candidate feature the build measures, on the training split only, its association with `Source`, `Year` and `Severity`. Categorical and boolean features use bias-corrected Cramer's V. Numeric features use eta squared. Numeric features also get the association of their missing-value pattern. A feature with an association of 0.30 or more with Source or Year is marked for review in `reports/ml_dataset/tables/source_proxy_screen.csv`. The mark is a review prompt, not a deletion rule. Milestone 6 reports how the model result changes with and without every marked feature.

## Checks run by the build

The build fails when any of these is false: row count equals the cleaned input, target values are 1 to 4, every row has one split, no split is empty, splits are strictly ordered in time, splits follow the configured cutoffs, IDs are unique across splits, the dataset columns equal the policy, no feature column is a leaking column, and all four classes exist in training. It warns when a class has fewer than 1,000 records in a split, when 95% or more of a class in a split comes from one source, when test rows carry categories never seen in training, and when the input contains uncataloged columns.

## Plan for Milestone 6

1. Majority-class baseline on validation and test.
2. Models on `core` with training-only preprocessing and class weights or training-only resampling.
3. Ablations: `core_plus_missingness`, `core_plus_geo_keys`, `ablation_with_source`.
4. Metrics: per-class precision, recall and F1, macro F1, weighted F1, balanced accuracy, confusion matrix, accuracy as secondary. All reported overall, by source and on the de-duplicated subset.
5. Training sample size chosen from the measured free memory of the PC, because the training split has about 4.2 million rows (4,155,556 by the Milestone 4 yearly counts).
