from us_accidents.training.report import markdown_table

LOW_RECALL = 0.5
TOP_FEATURES = 10


def records(table) -> list:
    return table.to_dict(orient="records")


def findings(context: dict) -> list:
    tables = context["tables"]
    lines = []
    summaries = tables["split_metrics"].set_index("split")
    for split in ("validation", "test"):
        row = summaries.loc[split]
        lines.append(
            f"- {split.title()}: macro F1 {row['macro_f1']:.4f}, balanced accuracy {row['balanced_accuracy']:.4f}, "
            f"accuracy {row['accuracy']:.4f}. Predicting the most frequent class for every record gives accuracy "
            f"{context['majority_accuracy'][split]:.4f}."
        )
    test_classes = tables["split_class_metrics"].query("split == 'test' and support > 0")
    for row in test_classes[test_classes["recall"] < LOW_RECALL].itertuples():
        lines.append(f"- Severity {row.severity} test recall is {row.recall:.4f} on {row.support} records.")
    probability = tables["probability_scores"].set_index(["split", "predictor"])
    for split in ("validation", "test"):
        model = probability.loc[(split, "model"), "log_loss"]
        constant = probability.loc[(split, "training_class_shares"), "log_loss"]
        comparison = "better" if model < constant else "not better"
        lines.append(
            f"- {split.title()} log loss is {model:.4f} against {constant:.4f} for constant training class shares, "
            f"so the probabilities are {comparison} than that reference."
        )
    return lines


def suitability(context: dict) -> str:
    test_classes = context["tables"]["split_class_metrics"].query("split == 'test' and support > 0")
    weak = [str(row.severity) for row in test_classes[test_classes["recall"] < LOW_RECALL].itertuples()]
    if weak:
        return (
            f"Test recall is below {LOW_RECALL} for severity {', '.join(weak)}. The model is suitable only for "
            "demonstrating the pipeline. It must not support operational, safety or emergency decisions."
        )
    return "The model is a research demonstration. It must not support safety or emergency decisions."


def build_model_card(context: dict) -> str:
    run = context["run"]
    tables = context["tables"]
    metric_columns = ["split", "records", "classes_present", "macro_f1", "weighted_f1", "balanced_accuracy", "accuracy"]
    class_columns = ["split", "severity", "support", "predicted", "precision", "recall", "f1"]
    importance = tables["permutation_importance"].query("split == 'test'").head(TOP_FEATURES)
    split_rows = [
        {"split": name, "records": counts["records"], **{f"severity_{label}": counts[label] for label in (1, 2, 3, 4)}}
        for name, counts in context["split_counts"].items()
    ]
    sections = [
        "# Model card: reported accident severity classifier",
        "## Model",
        f"- Name: {run['selected_model']}\n- Training run (UTC): {run['generated_utc']}\n- Python: {run['python_version']}\n"
        f"- scikit-learn: {run['scikit_learn_version']}\n- Selection rule: {run['selection_rule']}\n"
        f"- Evaluation mode: {context['mode']}",
        "## Intended use",
        "Classify an already reported accident into the four-class `Severity` field of US Accidents (2016-2023) by "
        "Sobhan Moosavi, using information available at report time. `Severity` describes reported traffic impact. "
        "It is not injury or fatality severity, and the model does not predict whether an accident will occur.",
        suitability(context),
        "## Data and split",
        f"Training is before {context['train_end']}, validation runs up to {context['validation_end']}, and test follows. "
        "Training uses a deterministic sample of the training period.",
        markdown_table(split_rows, ["split", "records", "severity_1", "severity_2", "severity_3", "severity_4"]),
        "## Features",
        ", ".join(f"`{name}`" for name in run["features"]),
        "Identifiers, end time, duration, distance, end coordinates, year and source are not inputs.",
        "## Key results",
        "\n".join(findings(context)),
        "## Metrics",
        markdown_table(records(tables["split_metrics"]), metric_columns),
        markdown_table(records(tables["split_class_metrics"]), class_columns),
        "## Performance by source",
        markdown_table(records(tables["source_metrics"]), ["split", "source", *metric_columns[1:]]),
        "## Probability quality",
        markdown_table(records(tables["probability_scores"]), ["split", "predictor", "log_loss", "brier_score"]),
        markdown_table(records(tables["average_precision"]), ["split", "severity", "prevalence", "average_precision", "lift_over_prevalence"]),
        "## Most influential feature groups on a test sample",
        markdown_table(records(importance), ["feature_group", "log_loss_increase", "macro_f1_drop"]),
        "Permutation importance shows what this model relies on. It does not show causes. Related features are shuffled together.",
        "## Limitations",
        "- Class shares and the severity labelling differ strongly by year and source.\n"
        "- Validation holds very few class 1 records, which makes class 1 validation metrics and model selection unstable.\n"
        "- Hyperparameters were fixed and not tuned.\n"
        "- Group macro F1 and balanced accuracy average only the classes present in the group.\n"
        "- Records are accidents only, with no exposure data, so no result describes risk.\n"
        "- Check the dataset licence and attribution terms before any redistribution or commercial use.",
    ]
    return "\n\n".join(sections) + "\n"
