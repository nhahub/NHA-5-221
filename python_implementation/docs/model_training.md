# Model preprocessing and comparison

## Inputs

- `data/processed/us_accidents_clean.parquet` from Milestone 3.
- `reports/ml_dataset/ml_dataset_summary.json` for the cutoffs and feature sets.
- `reports/ml_dataset/tables/split_summary.csv` for the expected split counts.

The run stops if the split and class counts differ from Milestone 5. `State_County` and `State_City` are rebuilt from `State`, `County` and `City`.

## Leakage rules

- Splits are chronological and use the Milestone 5 cutoffs.
- Imputers, scalers, category encoders and frequency maps are fitted on training rows only, inside each saved pipeline.
- Numeric and Boolean features use training median imputation for every model, so missingness enters only through the explicit indicator features.
- `Source` appears only in `boosting_source_ablation`, which cannot be selected.

## Training samples

Training uses a deterministic hash sample with natural class proportions: about 800,000 rows for the baseline, tree and boosting models, 400,000 for the random forest and 300,000 for logistic regression. Validation and test are scored in full.

## Experiments

| Model | Feature set | Class weight | Selectable |
| --- | --- | --- | --- |
| dummy_majority | core | none | no |
| logistic_core | core | balanced | yes |
| tree_core | core | balanced | yes |
| forest_core | core | balanced | yes |
| boosting_core | core | balanced | yes |
| boosting_unweighted_core | core | none | yes |
| boosting_missingness | core_plus_missingness | balanced | yes |
| boosting_geo_keys | core_plus_geo_keys | balanced | yes |
| boosting_full_candidate | full_candidate | balanced | yes |
| boosting_source_ablation | ablation_with_source | balanced | no |

Gradient boosting was chosen in advance as the family for the feature-set experiments. Hyperparameters are fixed and are not tuned.

## Selection and reporting

The selection rule is the highest validation macro F1 among selectable models, then the highest balanced accuracy. Only the baseline and the selected model are scored on test. Metrics are reported overall, without same-event flagged rows, and by source. Macro F1 and balanced accuracy for a group average only the classes present in that group.

## Limitations

- Validation holds 151 class 1 records, so class 1 validation metrics are unstable and affect macro F1.
- Several classes depend strongly on one source, so overall scores must be read together with the source breakdown.
- Class-weighted models produce probabilities that are not calibrated to observed class shares.
- Severity is reported traffic impact, not injury or fatality severity.

## Outputs

- `reports/model_comparison/`: comparison, group, class and confusion matrix tables, checks, summary and report.
- `artifacts/models/`: one fitted pipeline per model and `selected_model.json`. These files are not to be committed.
