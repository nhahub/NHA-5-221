# Model card: reported accident severity classifier

## Model

- Name: boosting_unweighted_core
- Training run (UTC): 2026-12-04T09:12:00+00:00
- Python: 3.14.0
- scikit-learn: 1.9.1
- Selection rule: highest validation macro F1 among eligible models, then highest balanced accuracy
- Evaluation mode: full

## Intended use

Classify an already reported accident into the four-class `Severity` field of US Accidents (2016-2023) by Sobhan Moosavi, using information available at report time. `Severity` describes reported traffic impact. It is not injury or fatality severity, and the model does not predict whether an accident will occur.

Test recall is below 0.5 for severity 1, 3, 4. The model is suitable only for demonstrating the pipeline. It must not support operational, safety or emergency decisions.

## Data and split

Training is before 2021-01-01, validation runs up to 2022-01-01, and test follows. Training uses a deterministic sample of the training period.

| split | records | severity_1 | severity_2 | severity_3 | severity_4 |
| --- | --- | --- | --- | --- | --- |
| train | 4155556 | 29340 | 2929435 | 1073295 | 123486 |
| validation | 1563753 | 151 | 1384628 | 148085 | 30889 |
| test | 2009085 | 37875 | 1842918 | 77957 | 50335 |

## Features

`IsWeekend`, `Time_Of_Day`, `Hour_Sin`, `Hour_Cos`, `DayOfWeek_Sin`, `DayOfWeek_Cos`, `Month_Sin`, `Month_Cos`, `Start_Lat`, `Start_Lng`, `State`, `Timezone`, `Temperature(F)`, `Wind_Chill(F)`, `Humidity(%)`, `Pressure(in)`, `Visibility(mi)`, `Wind_Speed(mph)`, `Precipitation(in)`, `Wind_Dir_Bucket`, `Weather_Bucket`, `Amenity`, `Bump`, `Crossing`, `Give_Way`, `Junction`, `No_Exit`, `Railway`, `Roundabout`, `Station`, `Stop`, `Traffic_Calming`, `Traffic_Signal`, `Sunrise_Sunset`, `Civil_Twilight`

Identifiers, end time, duration, distance, end coordinates, year and source are not inputs.

## Key results

- Validation: macro F1 0.3217, balanced accuracy 0.3303, accuracy 0.8164. Predicting the most frequent class for every record gives accuracy 0.8855.
- Test: macro F1 0.2847, balanced accuracy 0.3338, accuracy 0.7880. Predicting the most frequent class for every record gives accuracy 0.9173.
- Severity 1 test recall is 0.0016 on 37875 records.
- Severity 3 test recall is 0.4330 on 77957 records.
- Severity 4 test recall is 0.0614 on 50335 records.
- Validation log loss is 0.4572 against 0.5077 for constant training class shares, so the probabilities are better than that reference.
- Test log loss is 0.6166 against 0.5547 for constant training class shares, so the probabilities are not better than that reference.

## Metrics

| split | records | classes_present | macro_f1 | weighted_f1 | balanced_accuracy | accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| test | 2009085 | 1 2 3 4 | 0.2847 | 0.8179 | 0.3338 | 0.7880 |
| validation | 1563753 | 1 2 3 4 | 0.3217 | 0.8253 | 0.3303 | 0.8164 |

| split | severity | support | predicted | precision | recall | f1 |
| --- | --- | --- | --- | --- | --- | --- |
| test | 1 | 37875 | 3929 | 0.0150 | 0.0016 | 0.0028 |
| test | 2 | 1842918 | 1662933 | 0.9298 | 0.8390 | 0.8821 |
| test | 3 | 77957 | 318612 | 0.1060 | 0.4330 | 0.1703 |
| test | 4 | 50335 | 23611 | 0.1309 | 0.0614 | 0.0836 |
| validation | 1 | 151 | 2471 | 0.0000 | 0.0000 | 0.0000 |
| validation | 2 | 1384628 | 1332447 | 0.9142 | 0.8797 | 0.8966 |
| validation | 3 | 148085 | 211442 | 0.2681 | 0.3828 | 0.3153 |
| validation | 4 | 30889 | 17393 | 0.1040 | 0.0586 | 0.0749 |

## Performance by source

| split | source | records | classes_present | macro_f1 | weighted_f1 | balanced_accuracy | accuracy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| test | Source1 | 1772903 | 2 4 | 0.4918 | 0.8769 | 0.4481 | 0.8127 |
| test | Source2 | 219411 | 1 2 3 4 | 0.3285 | 0.5388 | 0.3462 | 0.6041 |
| test | Source3 | 16771 | 1 2 3 4 | 0.3019 | 0.4804 | 0.3290 | 0.5799 |
| validation | Source1 | 1113668 | 2 4 | 0.4968 | 0.8960 | 0.4624 | 0.8426 |
| validation | Source2 | 431482 | 1 2 3 4 | 0.3495 | 0.7190 | 0.3393 | 0.7477 |
| validation | Source3 | 18603 | 1 2 3 4 | 0.3220 | 0.8024 | 0.3090 | 0.8355 |

## Probability quality

| split | predictor | log_loss | brier_score |
| --- | --- | --- | --- |
| test | model | 0.6166 | 0.3077 |
| test | training_class_shares | 0.5547 | 0.2495 |
| validation | model | 0.4572 | 0.2611 |
| validation | training_class_shares | 0.5077 | 0.2661 |

| split | severity | prevalence | average_precision | lift_over_prevalence |
| --- | --- | --- | --- | --- |
| test | 1 | 0.0189 | 0.0215 | 1.1383 |
| test | 2 | 0.9173 | 0.9414 | 1.0263 |
| test | 3 | 0.0388 | 0.1077 | 2.7765 |
| test | 4 | 0.0251 | 0.0818 | 3.2657 |
| validation | 1 | 0.0001 | 0.0001 | 0.9497 |
| validation | 2 | 0.8855 | 0.9578 | 1.0817 |
| validation | 3 | 0.0947 | 0.2830 | 2.9886 |
| validation | 4 | 0.0198 | 0.0666 | 3.3705 |

## Most influential feature groups on a test sample

| feature_group | log_loss_increase | macro_f1_drop |
| --- | --- | --- |
| position | 0.0531 | 0.0341 |
| month_of_year | 0.0147 | 0.0061 |
| Pressure(in) | 0.0068 | -0.0005 |
| hour_of_day | 0.0044 | 0.0039 |
| Wind_Dir_Bucket | 0.0037 | 0.0011 |
| Junction | 0.0028 | 0.0012 |
| Temperature(F) | 0.0019 | 0.0005 |
| Wind_Speed(mph) | 0.0018 | -0.0008 |
| Humidity(%) | 0.0003 | 0.0006 |
| day_of_week | 0.0003 | -0.0007 |

Permutation importance shows what this model relies on. It does not show causes. Related features are shuffled together.

## Limitations

- Class shares and the severity labelling differ strongly by year and source.
- Validation holds very few class 1 records, which makes class 1 validation metrics and model selection unstable.
- Hyperparameters were fixed and not tuned.
- Group macro F1 and balanced accuracy average only the classes present in the group.
- Records are accidents only, with no exposure data, so no result describes risk.
- Check the dataset licence and attribution terms before any redistribution or commercial use.
