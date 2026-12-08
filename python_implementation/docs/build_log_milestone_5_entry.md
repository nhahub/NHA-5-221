
## Milestone 5 - ML dataset and feature policy (2026-12-04)

Delivered
- New package src/us_accidents/ml: feature_policy, leakage, settings, progress, dataset, coverage, association, validation, report and a command entry point (python -m us_accidents.ml).
- Policy that classifies all 82 cleaned columns, five feature sets and a leakage guard.
- Chronological split: train before 2021-01-01, validation 2021, test from 2022-01-01. Cutoffs are options.
- ML dataset file data/processed/ml/ml_dataset.parquet and reports in reports/ml_dataset.
- Source and year proxy screen, class coverage by split, source and year, candidate cutoff comparison, unseen category rates, and 18 build checks.
- docs/ml_feature_policy.md and docs/eda_findings_confirmed.md.
- tests/test_ml_dataset.py with 49 tests.

Findings from the Milestone 4 review that shaped the policy
- Class 4 is 93.0 percent Source1 and class 3 is 85.2 percent Source2.
- Source1 has no class 3 records from 2021 onward.
- End coordinates are missing for all of Source2 and Source3.
- The share of classes 3 and 4 falls from 35.65 percent in 2018 to 2.86 percent in 2023.

Decisions
- Source, Year, End_Time, Duration_min, Distance(mi), End_Lat, End_Lng, End_Coordinates_Missing, Street, Zipcode and Airport_Code are not model features.
- Rows flagged as same-event duplicates stay in all splits. Evaluation is reported with and without them.
- No existing project file was edited. The milestone adds new files only.

Test status
- Claude sandbox, synthetic data: 49 new tests passed. The combined suite was not run there because the earlier project files were not available.
- Full 1,000,000-row synthetic run of the command with a 2 GiB memory limit: finished without errors in about 5 seconds.
- User PC with the real data: pending.
