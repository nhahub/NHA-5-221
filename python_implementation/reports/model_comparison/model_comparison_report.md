# Model comparison report

- Mode: full
- Selected model: boosting_unweighted_core
- Selection rule: highest validation macro F1 among eligible models, then highest balanced accuracy
- Validation rows: 1563753
- Test rows: 2009085
- Elapsed seconds: 1483.5

Severity is the reported traffic impact. It is not injury or fatality severity. Test results are reported only for the baseline and the selected model.

## Validation comparison

| model | feature_set | class_weight | train_rows | eligible | macro_f1 | balanced_accuracy | weighted_f1 | accuracy | fit_seconds | predict_seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dummy_majority | core | none | 798957 | False | 0.2348 | 0.2500 | 0.8317 | 0.8855 | 10.7000 | 10.5000 |
| logistic_core | core | balanced | 298949 | True | 0.2128 | 0.3667 | 0.5167 | 0.3980 | 267.5000 | 7.7000 |
| tree_core | core | balanced | 798957 | True | 0.2306 | 0.3809 | 0.5630 | 0.4445 | 36.3000 | 10.2000 |
| forest_core | core | balanced | 399021 | True | 0.2392 | 0.3767 | 0.5891 | 0.4721 | 20.1000 | 16.4000 |
| boosting_core | core | balanced | 798957 | True | 0.2765 | 0.4341 | 0.6435 | 0.5405 | 103.1000 | 54.2000 |
| boosting_unweighted_core | core | none | 798957 | True | 0.3217 | 0.3303 | 0.8253 | 0.8164 | 99.6000 | 45.3000 |
| boosting_missingness | core_plus_missingness | balanced | 798957 | True | 0.2790 | 0.4383 | 0.6492 | 0.5478 | 119.6000 | 59.1000 |
| boosting_geo_keys | core_plus_geo_keys | balanced | 798957 | True | 0.2858 | 0.4597 | 0.6521 | 0.5524 | 75.0000 | 44.9000 |
| boosting_full_candidate | full_candidate | balanced | 798957 | True | 0.2878 | 0.4567 | 0.6575 | 0.5584 | 71.5000 | 68.5000 |
| boosting_source_ablation | ablation_with_source | balanced | 798957 | False | 0.3562 | 0.5212 | 0.6635 | 0.5555 | 85.7000 | 45.2000 |

## Selected model on validation, by group

| group | records | classes_present | macro_f1 | weighted_f1 | balanced_accuracy | accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| Source1 | 1113668 | 2 4 | 0.4968 | 0.8960 | 0.4624 | 0.8426 |
| Source2 | 431482 | 1 2 3 4 | 0.3495 | 0.7190 | 0.3393 | 0.7477 |
| Source3 | 18603 | 1 2 3 4 | 0.3220 | 0.8024 | 0.3090 | 0.8355 |
| all | 1563753 | 1 2 3 4 | 0.3217 | 0.8253 | 0.3303 | 0.8164 |
| without_same_event | 1500417 | 1 2 3 4 | 0.3175 | 0.8338 | 0.3271 | 0.8231 |

## Selected model on validation, by class

| group | severity | support | predicted | precision | recall | f1 |
| --- | --- | --- | --- | --- | --- | --- |
| all | 1 | 151 | 2471 | 0.0000 | 0.0000 | 0.0000 |
| all | 2 | 1384628 | 1332447 | 0.9142 | 0.8797 | 0.8966 |
| all | 3 | 148085 | 211442 | 0.2681 | 0.3828 | 0.3153 |
| all | 4 | 30889 | 17393 | 0.1040 | 0.0586 | 0.0749 |
| without_same_event | 1 | 151 | 2335 | 0.0000 | 0.0000 | 0.0000 |
| without_same_event | 2 | 1335927 | 1280491 | 0.9196 | 0.8815 | 0.9001 |
| without_same_event | 3 | 147898 | 203289 | 0.2785 | 0.3828 | 0.3224 |
| without_same_event | 4 | 16441 | 14302 | 0.0508 | 0.0442 | 0.0473 |

## Selected model on test, by group

| group | records | classes_present | macro_f1 | weighted_f1 | balanced_accuracy | accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| Source1 | 1772903 | 2 4 | 0.4918 | 0.8769 | 0.4481 | 0.8127 |
| Source2 | 219411 | 1 2 3 4 | 0.3285 | 0.5388 | 0.3462 | 0.6041 |
| Source3 | 16771 | 1 2 3 4 | 0.3019 | 0.4804 | 0.3290 | 0.5799 |
| all | 2009085 | 1 2 3 4 | 0.2847 | 0.8179 | 0.3338 | 0.7880 |
| without_same_event | 1908225 | 1 2 3 4 | 0.2802 | 0.8326 | 0.3311 | 0.8001 |

## Selected model on test, by class

| group | severity | support | predicted | precision | recall | f1 |
| --- | --- | --- | --- | --- | --- | --- |
| all | 1 | 37875 | 3929 | 0.0150 | 0.0016 | 0.0028 |
| all | 2 | 1842918 | 1662933 | 0.9298 | 0.8390 | 0.8821 |
| all | 3 | 77957 | 318612 | 0.1060 | 0.4330 | 0.1703 |
| all | 4 | 50335 | 23611 | 0.1309 | 0.0614 | 0.0836 |
| without_same_event | 1 | 37829 | 3698 | 0.0160 | 0.0016 | 0.0028 |
| without_same_event | 2 | 1771591 | 1587682 | 0.9398 | 0.8422 | 0.8883 |
| without_same_event | 3 | 77829 | 298444 | 0.1130 | 0.4331 | 0.1792 |
| without_same_event | 4 | 20976 | 18401 | 0.0542 | 0.0475 | 0.0506 |

## Baseline on test

| model | records | classes_present | macro_f1 | weighted_f1 | balanced_accuracy | accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| dummy_majority | 2009085 | 1 2 3 4 | 0.2392 | 0.8777 | 0.2500 | 0.9173 |

## Checks

| check | status | observed |
| --- | --- | --- |
| split_counts_match_milestone_5 | pass | all splits match |
| feature_sets_free_of_leakage | pass | none |
| saved_models_reload_identically | pass | all models |
| selected_model_beats_baseline | pass | 0.3217 vs 0.2348 |
| all_models_converged | pass | all models |
