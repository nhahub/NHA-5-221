# Model comparison report

- Mode: quick
- Selected model: boosting_full_candidate
- Selection rule: highest validation macro F1 among eligible models, then highest balanced accuracy
- Validation rows: 99624
- Test rows: 100773
- Elapsed seconds: 315.9

Severity is the reported traffic impact. It is not injury or fatality severity. Test results are reported only for the baseline and the selected model.

## Validation comparison

| model | feature_set | class_weight | train_rows | eligible | macro_f1 | balanced_accuracy | weighted_f1 | accuracy | fit_seconds | predict_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dummy_majority | core | none | 59532 | False | 0.2347 | 0.2500 | 0.8308 | 0.8848 | 0.3000 | 0.7000 |
| logistic_core | core | balanced | 39650 | True | 0.2152 | 0.3740 | 0.5202 | 0.4016 | 127.7000 | 0.8000 |
| tree_core | core | balanced | 59532 | True | 0.2097 | 0.3407 | 0.5225 | 0.4002 | 1.8000 | 0.8000 |
| forest_core | core | balanced | 39650 | True | 0.2226 | 0.3626 | 0.5548 | 0.4322 | 1.4000 | 1.0000 |
| boosting_core | core | balanced | 59532 | True | 0.2929 | 0.3695 | 0.7200 | 0.6524 | 17.8000 | 1.9000 |
| boosting_unweighted_core | core | none | 59532 | True | 0.3069 | 0.3176 | 0.8185 | 0.8089 | 7.9000 | 1.8000 |
| boosting_missingness | core_plus_missingness | balanced | 59532 | True | 0.2967 | 0.3667 | 0.7308 | 0.6675 | 9.2000 | 2.1000 |
| boosting_geo_keys | core_plus_geo_keys | balanced | 59532 | True | 0.3090 | 0.4082 | 0.7285 | 0.6630 | 22.4000 | 4.5000 |
| boosting_full_candidate | full_candidate | balanced | 59532 | True | 0.3122 | 0.4020 | 0.7383 | 0.6766 | 37.0000 | 4.9000 |
| boosting_source_ablation | ablation_with_source | balanced | 59532 | False | 0.3605 | 0.4686 | 0.7690 | 0.7020 | 36.2000 | 4.2000 |

## Selected model on validation, by group

| group | records | classes_present | macro_f1 | weighted_f1 | balanced_accuracy | accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| Source1 | 70804 | 2 4 | 0.4767 | 0.7848 | 0.5130 | 0.6663 |
| Source2 | 27682 | 1 2 3 4 | 0.3579 | 0.7152 | 0.3775 | 0.6988 |
| Source3 | 1138 | 2 3 4 | 0.4837 | 0.7829 | 0.5961 | 0.7733 |
| all | 99624 | 1 2 3 4 | 0.3122 | 0.7383 | 0.4020 | 0.6766 |
| without_same_event | 95513 | 1 2 3 4 | 0.2987 | 0.7464 | 0.3852 | 0.6832 |

## Selected model on validation, by class

| group | severity | support | predicted | precision | recall | f1 |
| --- | --- | --- | --- | --- | --- | --- |
| all | 1 | 10 | 1031 | 0.0000 | 0.0000 | 0.0000 |
| all | 2 | 88152 | 65349 | 0.9366 | 0.6943 | 0.7975 |
| all | 3 | 9554 | 26001 | 0.2141 | 0.5826 | 0.3131 |
| all | 4 | 1908 | 7243 | 0.0873 | 0.3312 | 0.1381 |
| without_same_event | 1 | 10 | 1006 | 0.0000 | 0.0000 | 0.0000 |
| without_same_event | 2 | 84966 | 63201 | 0.9405 | 0.6996 | 0.8023 |
| without_same_event | 3 | 9544 | 25229 | 0.2204 | 0.5826 | 0.3198 |
| without_same_event | 4 | 993 | 6077 | 0.0423 | 0.2588 | 0.0727 |

## Selected model on test, by group

| group | records | classes_present | macro_f1 | weighted_f1 | balanced_accuracy | accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| Source1 | 88899 | 2 4 | 0.4612 | 0.7415 | 0.4882 | 0.6094 |
| Source2 | 11020 | 1 2 3 4 | 0.3260 | 0.5291 | 0.3638 | 0.5568 |
| Source3 | 854 | 1 2 3 | 0.4033 | 0.4875 | 0.4420 | 0.5422 |
| all | 100773 | 1 2 3 4 | 0.2677 | 0.6968 | 0.4051 | 0.6031 |
| without_same_event | 95726 | 1 2 3 4 | 0.2497 | 0.7093 | 0.3900 | 0.6121 |

## Selected model on test, by class

| group | severity | support | predicted | precision | recall | f1 |
| --- | --- | --- | --- | --- | --- | --- |
| all | 1 | 1914 | 1595 | 0.0226 | 0.0188 | 0.0205 |
| all | 2 | 92495 | 60980 | 0.9418 | 0.6209 | 0.7484 |
| all | 3 | 3850 | 29368 | 0.0823 | 0.6275 | 0.1455 |
| all | 4 | 2514 | 8830 | 0.1006 | 0.3532 | 0.1566 |
| without_same_event | 1 | 1911 | 1548 | 0.0233 | 0.0188 | 0.0208 |
| without_same_event | 2 | 88943 | 58910 | 0.9481 | 0.6280 | 0.7555 |
| without_same_event | 3 | 3838 | 27948 | 0.0862 | 0.6279 | 0.1516 |
| without_same_event | 4 | 1034 | 7320 | 0.0403 | 0.2853 | 0.0706 |

## Baseline on test

| model | records | classes_present | macro_f1 | weighted_f1 | balanced_accuracy | accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| dummy_majority | 100773 | 1 2 3 4 | 0.2393 | 0.8785 | 0.2500 | 0.9179 |

## Checks

| check | status | observed |
| --- | --- | --- |
| split_counts_match_milestone_5 | pass | all splits match |
| feature_sets_free_of_leakage | pass | none |
| saved_models_reload_identically | pass | all models |
| selected_model_beats_baseline | pass | 0.3122 vs 0.2347 |
| all_models_converged | pass | all models |
