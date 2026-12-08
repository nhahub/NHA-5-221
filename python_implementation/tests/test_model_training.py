import json

import joblib
import numpy as np
import pandas as pd
import pytest

from us_accidents.training.command import build_options, build_parser, main
from us_accidents.training.contract import TrainingInputError, forbidden_in, load_contract
from us_accidents.training.data import AccidentData
from us_accidents.training.metrics import class_scores, count_matrix, summary_scores
from us_accidents.training.models import BASELINE_NAME, EXPERIMENTS, build_pipeline
from us_accidents.training.preprocessing import FrequencyEncoder, build_preprocessor
from us_accidents.training.runner import chosen_experiments, select_model

CORE = ["Hour_Sin", "Start_Lat", "Temperature(F)", "State", "Weather_Bucket", "Junction"]
FEATURE_SETS = {
    "core": CORE,
    "core_plus_missingness": CORE + ["Temperature_Missing"],
    "core_plus_geo_keys": CORE + ["State_County", "State_City"],
    "full_candidate": CORE + ["Temperature_Missing", "State_County", "State_City"],
    "ablation_with_source": CORE + ["meta_Source"],
}


def synthetic_frame(rows: int = 3000) -> pd.DataFrame:
    generator = np.random.default_rng(7)
    severity = generator.choice([1, 2, 3, 4], size=rows, p=[0.1, 0.5, 0.25, 0.15])
    year = np.repeat([2019, 2021, 2022], rows // 3)
    day = pd.to_timedelta(generator.integers(0, 360, size=rows), unit="D")
    temperature = severity * 10 + generator.normal(0, 3, size=rows)
    temperature[::17] = np.nan
    city = generator.choice(["Alpha", "Beta", None], size=rows).astype(object)
    return pd.DataFrame(
        {
            "ID": [f"A-{index}" for index in range(rows)],
            "Source": generator.choice(["Source1", "Source2"], size=rows),
            "Severity": severity,
            "Start_Time": pd.to_datetime(year.astype(str)) + day,
            "Flag_Same_Event_Other_ID": generator.random(rows) < 0.05,
            "Hour_Sin": generator.uniform(-1, 1, size=rows),
            "Start_Lat": generator.uniform(25, 48, size=rows),
            "Temperature(F)": temperature,
            "Temperature_Missing": np.isnan(temperature),
            "State": generator.choice(["CA", "TX"], size=rows),
            "County": generator.choice(["North", "South"], size=rows),
            "City": city,
            "Weather_Bucket": generator.choice(["Clear", "Rain", "Unavailable"], size=rows),
            "Junction": generator.random(rows) < 0.2,
        }
    )


def write_project(tmp_path, frame: pd.DataFrame):
    parquet = tmp_path / "clean.parquet"
    frame.to_parquet(parquet, index=False)
    contract = tmp_path / "ml_dataset"
    (contract / "tables").mkdir(parents=True)
    summary = {"train_end": "2021-01-01", "validation_end": "2022-01-01", "feature_sets": FEATURE_SETS}
    (contract / "ml_dataset_summary.json").write_text(json.dumps(summary), encoding="utf-8")
    rows = []
    for split, year in (("train", 2019), ("validation", 2021), ("test", 2022)):
        part = frame[frame.Start_Time.dt.year == year]
        counts = {f"severity_{label}": int((part.Severity == label).sum()) for label in (1, 2, 3, 4)}
        rows.append({"split": split, "records": len(part), **counts})
    pd.DataFrame(rows).to_csv(contract / "tables" / "split_summary.csv", index=False)
    return tmp_path


@pytest.fixture
def project(tmp_path):
    return write_project(tmp_path, synthetic_frame())


def arguments_for(project, *extra) -> list:
    return [
        "--input", str(project / "clean.parquet"),
        "--contract-dir", str(project / "ml_dataset"),
        "--report-dir", str(project / "reports"),
        "--model-dir", str(project / "models"),
        "--chunk-rows", "300",
        "--memory-limit-gib", "1",
        *extra,
    ]


def open_data(project) -> AccidentData:
    return AccidentData(project / "clean.parquet", load_contract(project / "ml_dataset"), 1.0)


def test_metrics_match_hand_calculation():
    matrix = count_matrix([1, 1, 2, 2], [1, 2, 2, 2])
    rows = class_scores(matrix)
    assert rows[0]["recall"] == 0.5
    assert rows[1]["precision"] == pytest.approx(2 / 3)
    assert rows[2]["recall"] is None
    scores = summary_scores(matrix)
    assert scores["classes_present"] == "1 2"
    assert scores["balanced_accuracy"] == 0.75
    assert scores["macro_f1"] == pytest.approx((2 / 3 + 0.8) / 2)


def test_frequency_encoder_uses_only_fitted_values():
    encoder = FrequencyEncoder().fit(pd.DataFrame({"key": ["a", "a", "b", "b"]}))
    encoded = encoder.transform(pd.DataFrame({"key": ["a", "unseen"]}))
    assert encoded[:, 0].tolist() == [0.5, 0.0]


def test_preprocessor_statistics_come_from_fit_rows():
    train = pd.DataFrame({"Temperature(F)": [10.0, 20.0, 30.0], "State": ["CA", "CA", "TX"]})
    later = pd.DataFrame({"Temperature(F)": [np.nan, 900.0], "State": ["NY", None]})
    preprocessor = build_preprocessor(["Temperature(F)", "State"], "tree").fit(train)
    transformed = preprocessor.transform(later)
    assert transformed[:, 0].tolist() == [20.0, 900.0]
    assert transformed[:, 1].tolist() == [-1.0, -1.0]


def test_leakage_columns_are_rejected():
    assert forbidden_in(["Duration_min", "State"], False) == ["Duration_min"]
    assert forbidden_in(["meta_Source"], False) == ["meta_Source"]
    assert forbidden_in(["meta_Source"], True) == []


def test_source_experiment_is_never_eligible():
    for experiment in EXPERIMENTS:
        if experiment.feature_set == "ablation_with_source":
            assert not experiment.eligible


def test_selection_ignores_ineligible_models():
    rows = [
        {"model": "a", "eligible": False, "macro_f1": 0.9, "balanced_accuracy": 0.9},
        {"model": "b", "eligible": True, "macro_f1": 0.4, "balanced_accuracy": 0.5},
        {"model": "c", "eligible": True, "macro_f1": 0.4, "balanced_accuracy": 0.6},
    ]
    assert select_model(rows) == "c"


def test_unknown_model_name_is_rejected():
    with pytest.raises(TrainingInputError):
        chosen_experiments(("nothing",))


def test_baseline_is_always_included():
    names = [experiment.name for experiment in chosen_experiments(("tree_core",))]
    assert names == [BASELINE_NAME, "tree_core"]


def test_quick_mode_uses_separate_folders():
    options = build_options(build_parser().parse_args(["--quick"]))
    assert options.report_directory.name == "quick"
    assert options.model_directory.name == "quick"
    assert options.mode == "quick"


def test_splits_follow_cutoffs_and_match_counts(project):
    data = open_data(project)
    assert data.split_counts() == data.contract.split_counts
    frame = data.sample("validation", CORE, 0, 42)
    assert set(frame.Start_Time.dt.year) == {2021}
    data.close()


def test_chunks_cover_every_row_once(project):
    data = open_data(project)
    ids = [value for frame in data.chunks("test", CORE, 0, 150, 42) for value in frame.ID]
    assert len(ids) == len(set(ids)) == data.contract.split_counts["test"]["records"]
    data.close()


def test_sampling_is_repeatable(project):
    data = open_data(project)
    first = data.sample("train", CORE, 300, 42)
    second = data.sample("train", CORE, 300, 42)
    assert first.ID.tolist() == second.ID.tolist()
    assert 200 < len(first) < 400
    data.close()


@pytest.mark.parametrize("experiment", EXPERIMENTS, ids=lambda experiment: experiment.name)
def test_every_experiment_fits_and_predicts(project, experiment):
    data = open_data(project)
    features = FEATURE_SETS[experiment.feature_set]
    train = data.sample("train", features, 0, 42)
    pipeline = build_pipeline(experiment, features, 42).fit(train[features], train.Severity)
    predicted = pipeline.predict(data.sample("test", features, 0, 42)[features])
    assert set(predicted) <= {1, 2, 3, 4}
    data.close()


def test_command_end_to_end(project):
    status = main(arguments_for(project, "--models", "tree_core", "boosting_geo_keys"))
    assert status == 0
    reports = project / "reports"
    run = json.loads((reports / "run_summary.json").read_text(encoding="utf-8"))
    assert run["selected_model"] in {"tree_core", "boosting_geo_keys"}
    comparison = pd.read_csv(reports / "comparison.csv")
    assert len(comparison) == 3
    groups = pd.read_csv(reports / "group_metrics.csv")
    assert {"all", "without_same_event", "Source1", "Source2"} <= set(groups.group)
    assert set(groups[groups.split == "test"].model) == {BASELINE_NAME, run["selected_model"]}
    model = joblib.load(project / "models" / f"{run['selected_model']}.joblib")
    assert hasattr(model, "predict_proba")
    assert (reports / "model_comparison_report.md").is_file()


def test_command_stops_when_counts_differ(project):
    path = project / "ml_dataset" / "tables" / "split_summary.csv"
    counts = pd.read_csv(path)
    counts.loc[0, "records"] += 1
    counts.to_csv(path, index=False)
    assert main(arguments_for(project, "--models", "tree_core")) == 2


def test_command_reports_missing_input(project):
    (project / "clean.parquet").unlink()
    assert main(arguments_for(project)) == 2
