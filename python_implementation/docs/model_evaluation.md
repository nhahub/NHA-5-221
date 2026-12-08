# Model evaluation

Run `python -m us_accidents.evaluation` after the training run. It loads the selected pipeline and does not refit or reselect anything.

## Analyses

- Class metrics overall, without same-event flagged rows, by source, by quarter, by quarter and source, and by state on test.
- Error distribution for every recorded class by source.
- Recorded shares, predicted shares and mean probabilities by quarter and by source.
- Log loss and Brier score against constant training class shares, average precision per class and calibration bins.
- Grouped permutation importance on samples of validation and test.

The full run checks that its macro F1 equals the value recorded by the training run.

## Outputs

- `reports/evaluation/`: tables, checks, summary and a copy of the model card.
- `reports/figures/evaluation/`: eight figures.
- `docs/model_card.md`: generated from the local results.
