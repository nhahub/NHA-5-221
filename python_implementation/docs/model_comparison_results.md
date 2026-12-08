# Model comparison results

Source: the local full run of 2026-12-04 (`reports/model_comparison`). All 5 checks passed.

## Validation

| Model | Macro F1 | Balanced accuracy | Accuracy |
| --- | --- | --- | --- |
| dummy_majority | 0.2348 | 0.2500 | 0.8855 |
| logistic_core | 0.2128 | 0.3667 | 0.3980 |
| tree_core | 0.2306 | 0.3809 | 0.4445 |
| forest_core | 0.2392 | 0.3767 | 0.4721 |
| boosting_core | 0.2765 | 0.4341 | 0.5405 |
| boosting_unweighted_core (selected) | 0.3217 | 0.3303 | 0.8164 |
| boosting_missingness | 0.2790 | 0.4383 | 0.5478 |
| boosting_geo_keys | 0.2858 | 0.4597 | 0.5524 |
| boosting_full_candidate | 0.2878 | 0.4567 | 0.5584 |
| boosting_source_ablation (not selectable) | 0.3562 | 0.5212 | 0.5555 |

## Selected model on test

Macro F1 0.2847 against 0.2392 for the baseline. Balanced accuracy 0.3338 against 0.2500. Accuracy 0.7880 against 0.9173.

| Severity | Support | Precision | Recall | F1 |
| --- | --- | --- | --- | --- |
| 1 | 37875 | 0.0150 | 0.0016 | 0.0028 |
| 2 | 1842918 | 0.9298 | 0.8390 | 0.8821 |
| 3 | 77957 | 0.1060 | 0.4330 | 0.1703 |
| 4 | 50335 | 0.1309 | 0.0614 | 0.0836 |

## Reading

- The selected model is only modestly better than the baseline on macro F1 and worse on accuracy.
- Severity 1 and 4 are rarely recovered.
- The model predicts severity 3 for 318612 test records against 77957 recorded.
- Adding `Source` raises validation macro F1 from 0.2765 to 0.3562 against the comparable `boosting_core`, which indicates that the label depends on the data provider.
- Class-weighted models reach higher balanced accuracy and much lower accuracy. The predeclared rule selected on macro F1, and the selection is not revisited after seeing test results.
