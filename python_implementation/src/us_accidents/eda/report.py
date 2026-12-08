from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from us_accidents.eda.figures import FigureRecord
from us_accidents.eda.insights import Insight
from us_accidents.reporting import atomic_write_text, markdown_table, write_csv, write_json

INLINE_TABLES = (
    ("overview", 1),
    ("severity_overall", 4),
    ("by_year", 12),
    ("by_source", 6),
    ("by_state", 15),
    ("city_concentration", 4),
    ("by_weather_bucket", 12),
    ("severity_association", 25),
    ("duration_by_severity", 6),
    ("distance_by_severity", 6),
)

INSIGHT_FIELDS = ["insight_id", "topic", "statement", "evidence_table", "figure", "denominator", "calculation"]
FIGURE_FIELDS = ["file_name", "title", "description", "tables"]

INTERPRETATION_RULES = (
    "Counts are recorded accident counts. They are not rates, and no exposure data (traffic volume, population, road length) is used.",
    "Severity is the reported impact on traffic. It is not injury severity or fatality, and nothing here measures danger to people.",
    "A group with more records is not a group with a higher chance of severe accidents. Shares of classes 3 and 4 compare groups of records only.",
    "Differences between years, sources and states can come from data-collection and coverage changes.",
    "Associations and correlations describe the data. They do not show cause.",
    "Duration, distance and end coordinates are known only after the event and are analysed descriptively.",
)


def rounded(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    for column in result.columns:
        if pd.api.types.is_float_dtype(result[column]):
            result[column] = result[column].round(6)
    return result


def write_frame(path: Path, frame: pd.DataFrame) -> Path:
    content = rounded(frame).to_csv(index=False, lineterminator="\n")
    return atomic_write_text(path, content)


def rows_of(frame: pd.DataFrame, limit: int | None = None) -> list[dict]:
    subset = frame if limit is None else frame.head(limit)
    return rounded(subset).astype(object).where(subset.notna(), None).to_dict("records")


def insight_markdown(insights: list[Insight]) -> str:
    lines = []
    for position, insight in enumerate(insights, start=1):
        figure = f" Figure: `{insight.figure}`." if insight.figure else ""
        lines += [
            f"### {position}. {insight.topic}: {insight.insight_id}",
            "",
            insight.statement,
            "",
            f"- Evidence: `{insight.evidence_table}`.{figure}",
            f"- Denominator: {insight.denominator}",
            f"- Calculation: {insight.calculation}",
            "",
        ]
    return "\n".join(lines)


def build_markdown(result: dict, parquet_path: Path, sample: bool) -> str:
    metadata = result["metadata"]
    tables = result["tables"]
    lines = [
        "# Exploratory data analysis report",
        "",
        f"- Generated (UTC): {datetime.now(timezone.utc).isoformat(timespec='seconds')}",
        f"- Mode: {'sample (first rows of the cleaned sample file)' if sample else 'full'}",
        f"- Input: {parquet_path}",
        f"- Records analysed: {metadata['records']}",
        f"- Tables: {metadata['tables']}; verified insights: {metadata['insights']}; figures: {metadata['figures']}",
        f"- Elapsed seconds: {metadata['elapsed_seconds']}",
        "",
        "## Interpretation rules",
        "",
        *[f"- {rule}" for rule in INTERPRETATION_RULES],
        "",
        "## Verified insights",
        "",
        insight_markdown(result["insights"]),
        "## Key tables",
        "",
    ]
    for name, limit in INLINE_TABLES:
        frame = tables[name]
        lines += [f"### {name}", "", markdown_table(rows_of(frame, limit), list(frame.columns)), ""]
    lines += ["## Figures", "", markdown_table([figure.__dict__ for figure in result["figures"]], FIGURE_FIELDS), ""]
    return "\n".join(lines)


def write_eda_outputs(result: dict, parquet_path: Path, sample: bool, report_directory: Path, figure_directory: Path) -> list[Path]:
    written: list[Path] = []
    table_directory = report_directory / "tables"
    for name, frame in result["tables"].items():
        written.append(write_frame(table_directory / f"{name}.csv", frame))
    insights: list[Insight] = result["insights"]
    figures: list[FigureRecord] = result["figures"]
    written.append(write_csv(report_directory / "verified_insights.csv", [item.as_dict() for item in insights], INSIGHT_FIELDS))
    written.append(atomic_write_text(report_directory / "verified_insights.md", "# Verified insights\n\n" + insight_markdown(insights)))
    written.append(write_csv(report_directory / "figure_index.csv", [figure.__dict__ for figure in figures], FIGURE_FIELDS))
    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": "sample" if sample else "full",
        "input_file": str(parquet_path),
        "figure_directory": str(figure_directory),
        "metadata": result["metadata"],
        "insight_ids": [item.insight_id for item in insights],
        "figure_files": [figure.file_name for figure in figures],
        "tables": sorted(result["tables"]),
    }
    written.append(write_json(report_directory / "eda_summary.json", summary))
    written.append(atomic_write_text(report_directory / "eda_report.md", build_markdown(result, parquet_path, sample)))
    return written
