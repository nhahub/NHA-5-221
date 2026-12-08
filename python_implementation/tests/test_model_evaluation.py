import json

import numpy as np
import pandas as pd
import pytest
from test_model_training import arguments_for, synthetic_frame, write_project

from us_accidents.evaluation.analysis import brier_value, error_table, log_loss_value
from us_accidents.evaluation.command import main as evaluate_main
from us_accidents.evaluation.importance import feature_groups
from us_accidents.training.command import main as train_main


@pytest.fixture(scope="module")
def trained(tmp_path_factory):
    folder = write_project(tmp_path_factory.mktemp("evaluation"), synthetic_frame())
    assert train_main(arguments_for(folder, "--models", "boosting_unweighted_core")) == 0
    return folder


def evaluation_arguments(folder, *extra) -> list:
    return [
        "--input", str(folder / "clean.parquet"),
        "--contract-dir", str(folder / "ml_dataset"),
        "--comparison-dir", str(folder / "reports"),
        "--model-dir", str(folder / "models"),
        "--report-dir", str(folder / "evaluation"),
        "--figure-dir", str(folder / "figures"),
        "--card-path", str(folder / "docs" / "model_card.md"),
        "--importance-rows", "300",
        "--importance-repeats", "2",
        "--minimum-state-records", "10",
        "--chunk-rows", "400",
        "--memory-limit-gib", "1",
        *extra,
    ]


def test_probability_scores_match_hand_calculation():
    actual = np.array([1, 2])
    probabilities = np.array([[0.5, 0.5, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]])
    assert log_loss_value(actual, probabilities) == pytest.approx(-np.log(0.5) / 2)
    assert brier_value(actual, probabilities) == pytest.approx(0.25)


def test_error_shares_sum_to_one_per_actual_class():
    scored = pd.DataFrame(
        {"split": ["test"] * 4, "source": ["Source1"] * 4, "actual": [2, 2, 2, 4], "predicted": [2, 3, 2, 2]}
    )
    table = error_table(scored)
    totals = table.groupby("actual")["share_of_actual"].sum()
    assert totals.tolist() == pytest.approx([1.0, 1.0])


def test_related_features_are_permuted_together():
    groups = feature_groups(["Hour_Sin", "Hour_Cos", "State", "Start_Lat", "Junction"])
    assert groups["hour_of_day"] == ["Hour_Sin", "Hour_Cos"]
    assert groups["position"] == ["Start_Lat", "State"]
    assert groups["Junction"] == ["Junction"]


def test_full_evaluation_matches_training_scores(trained):
    assert evaluate_main(evaluation_arguments(trained)) == 0
    reports = trained / "evaluation"
    checks = pd.read_csv(reports / "validation_checks.csv").set_index("check")
    assert checks.loc["scores_match_training_run", "status"] == "pass"
    assert checks.loc["all_rows_scored", "status"] == "pass"
    summary = json.loads((reports / "evaluation_summary.json").read_text(encoding="utf-8"))
    assert summary["mode"] == "full"
    assert len(list((trained / "figures").glob("*.png"))) == 8
    card = (trained / "docs" / "model_card.md").read_text(encoding="utf-8")
    assert "not injury or fatality severity" in card
    assert "boosting_unweighted_core" in card
    quarters = pd.read_csv(reports / "quarter_metrics.csv")
    assert quarters["records"].sum() == 2000
    states = pd.read_csv(reports / "state_metrics.csv")
    assert set(states["state"]) == {"CA", "TX"}


def test_sample_evaluation_is_labelled(trained):
    arguments = evaluation_arguments(trained, "--evaluation-rows", "300")
    assert evaluate_main(arguments) == 0
    summary = json.loads((trained / "evaluation" / "evaluation_summary.json").read_text(encoding="utf-8"))
    assert summary["mode"] == "sample"
    assert summary["status_counts"]["info"] == 2


def test_missing_model_is_reported(trained, tmp_path):
    arguments = evaluation_arguments(trained, "--model-dir", str(tmp_path / "absent"))
    assert evaluate_main(arguments) == 2
