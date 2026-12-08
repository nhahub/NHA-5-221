# Confirmed exploratory findings

Source: the full run of `python -m us_accidents.cli eda` on 7,728,394 cleaned records (2016-01-14 to 2023-03-31), reviewed from the returned `eda_results.zip` and `reports.zip`. The method and the table and figure mapping are in `docs/eda_findings.md`. Every statement here is read from a returned table or from `reports/eda/verified_insights.md`.

Counts are recorded accident counts, not rates. Severity is reported traffic impact, not injury or fatality. Differences between groups are descriptive and not causal.

## Dataset

| Item | Value |
| --- | --- |
| Records | 7,728,394 |
| Period | 2016-01-14 to 2023-03-31 |
| States | 49 |
| State-county pairs | 3,114 |
| State-city pairs | 20,323 |
| Sources | 3 |
| Duplicate IDs, exact duplicate rows, rows removed by cleaning | 0 |

## Target

| Class | Records | Share |
| --- | --- | --- |
| 1 | 67,366 | 0.87% |
| 2 | 6,156,981 | 79.67% |
| 3 | 1,299,337 | 16.81% |
| 4 | 204,710 | 2.65% |

Class 2 is 91.4 times as frequent as class 1. Accuracy alone is a misleading metric.

## Findings that change the modelling plan

1. **The label scheme differs by source.** Class 4 is 93.0% Source1. Class 3 is 85.2% Source2. Source1 has no class 3 records in 2021, 2022 or 2023. Class 1 in Source1 exists only in 2020 (28,206 records).
2. **The label distribution drifts.** The share of classes 3 and 4 is 35.65% in 2018 and 2.86% in 2023.
3. **The strongest associations describe collection.** Bias-corrected Cramer's V with Severity: End_Coordinates_Missing 0.407, Source 0.289, Flag_Same_Event_Other_ID 0.188, Year 0.186, State 0.144.
4. **End coordinates identify the source.** They are missing for 100% of Source2 and Source3 and 0% of Source1.
5. **Distance is a source convention.** Zero distance covers 42.73% of records: 9.28% of Source1, 85.02% of Source2, 93.05% of Source3.
6. **Weather missingness changes by year.** Missing precipitation: 90.93% in 2016, 3.66% in 2022.

## Time

- Fully covered years are 2017 to 2022. Yearly counts run from 718,093 (2017) to 1,762,452 (2022). Changes can reflect data-collection coverage.
- December has the most records (11.14%) and July the fewest (6.60%) in 2017 to 2022.
- 15.93% of records start on a weekend day. Friday has the most records (17.68%).
- Weekday peak start hours: 07:00 (8.43%), 08:00 (8.25%), 16:00 (7.84%). Weekend peaks: 14:00 (6.52%), 13:00 (6.40%), 15:00 (6.15%).
- Lighting: Day 69.03% of records, Night 30.67%, unavailable 0.30%.

## Geography

- California has the most records (1,741,433, 22.53%). California, Florida, Texas, South Carolina and New York hold 50.92%.
- Miami, FL has the most records (186,768). The 10 largest state-city pairs hold 15.76% of records with a city, the 100 largest 41.77%, the 1,000 largest 75.04%.

## Weather and road

- Clear 43.60% and Cloudy 40.37% of records. Weather unavailable for 2.29%.
- Share of classes 3 and 4 by weather bucket: Rain 23.06% (highest among large buckets), Windy 14.28% (lowest).
- Most frequent road annotations: Traffic_Signal 14.80%, Crossing 11.31%, Junction 7.39%.
- Share of classes 3 and 4 with the annotation present versus absent: Junction +7.92 percentage points, Crossing -14.00 points. Annotations occur together, and the source mix differs between them, so these are not independent effects.

## Duration

- Median duration 75 minutes, 95th percentile 360, 99th percentile 798. Medians by class: 45, 78, 44 and 128 minutes.
- 0.09% of records last more than 7 days. Duration is known only after the event and is excluded from the early-report model.

## Duplicate-event rows

338,409 records (4.38%) share an event key with a different ID. 18.17% of them are in classes 3 and 4 against 19.52% of the others. The flag rate is 22.7% for Source1 in 2020. Milestone 5 keeps these rows in training and reports evaluation with and without them (see `docs/ml_feature_policy.md`).

## Open items carried forward

- The cleaning report counts 164,922 shared event keys and the raw audit counts 133,271 groups. The two counts were not reconciled and the cause has not been verified. The flag is used as defined by the cleaning step.
- 44% of end coordinates are missing and 6,824 records have a duration above 7 days. Both are post-event information and do not enter the model.
