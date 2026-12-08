import logging
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter

logging.getLogger("matplotlib").setLevel(logging.WARNING)

SEVERITY_COLORS = {1: "#56B4E9", 2: "#009E73", 3: "#E69F00", 4: "#D55E00"}
SOURCE_COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"]
FIGURE_SIZE = (11, 6)
DPI = 150
MINIMUM_POINT_RECORDS = 1000


@dataclass(frozen=True)
class FigureRecord:
    file_name: str
    title: str
    description: str
    tables: str


def thousands(value: float, _position=None) -> str:
    if abs(value) >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if abs(value) >= 1_000:
        return f"{value / 1_000:.0f}k"
    return f"{value:.0f}"


def new_axes(title: str, subtitle: str = "", size: tuple = FIGURE_SIZE):
    figure, axes = plt.subplots(figsize=size)
    figure.suptitle(title, fontsize=14, fontweight="bold", x=0.01, ha="left")
    if subtitle:
        axes.set_title(subtitle, fontsize=9, loc="left", color="#444444")
    axes.spines[["top", "right"]].set_visible(False)
    return figure, axes


def finish(figure, directory: Path, file_name: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    figure.tight_layout()
    figure.savefig(directory / file_name, dpi=DPI)
    plt.close(figure)


def severity_columns() -> list[str]:
    return [f"severity_{value}_pct" for value in SEVERITY_COLORS]


def stacked_share(axes, frame: pd.DataFrame, label_column: str) -> None:
    labels = frame[label_column].astype(str).tolist()
    bottom = np.zeros(len(frame))
    for value, color in SEVERITY_COLORS.items():
        values = frame[f"severity_{value}_pct"].to_numpy()
        axes.bar(labels, values, bottom=bottom, color=color, label=f"Severity {value}")
        bottom += values
    axes.set_ylabel("Share of records (%)")
    axes.legend(ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.1), frameon=False)


def severity_distribution(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["severity_overall"]
    figure, axes = new_axes("Reported severity distribution", f"{int(frame['records'].sum()):,} records")
    colors = [SEVERITY_COLORS[int(value)] for value in frame["severity"]]
    bars = axes.bar(frame["severity"].astype(int).astype(str), frame["records"], color=colors)
    for bar, share in zip(bars, frame["share_pct"]):
        axes.annotate(
            f"{bar.get_height():,.0f}\n{share:.2f}%",
            (bar.get_x() + bar.get_width() / 2, bar.get_height()),
            ha="center",
            va="bottom",
            fontsize=9,
        )
    axes.set_xlabel("Severity class (reported traffic impact, not injury severity)")
    axes.set_ylabel("Records")
    axes.yaxis.set_major_formatter(FuncFormatter(thousands))
    name = "01_severity_distribution.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Reported severity distribution", "Bar chart of record counts and shares for severity classes 1 to 4.", "severity_overall.csv")


def records_by_year(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["by_year"]
    overview = tables["overview"].iloc[0]
    subtitle = f"Records from {str(overview['first_start'])[:10]} to {str(overview['last_start'])[:10]}; first and last year are partial"
    figure, axes = new_axes("Recorded accidents per year", subtitle)
    bars = axes.bar(frame["year"].astype(int).astype(str), frame["records"], color="#0072B2")
    for bar in bars:
        axes.annotate(f"{bar.get_height():,.0f}", (bar.get_x() + bar.get_width() / 2, bar.get_height()), ha="center", va="bottom", fontsize=8)
    axes.set_ylabel("Records")
    axes.yaxis.set_major_formatter(FuncFormatter(thousands))
    name = "02_records_by_year.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Recorded accidents per year", "Bar chart of record counts per calendar year with count labels.", "by_year.csv")


def severity_share_by_year(tables: dict, directory: Path) -> FigureRecord:
    figure, axes = new_axes("Severity mix by year", "Share of each year's records in each severity class")
    stacked_share(axes, tables["by_year"], "year")
    name = "03_severity_share_by_year.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Severity mix by year", "Stacked bars of severity class shares for every year.", "by_year.csv")


def source_lines(axes, frame: pd.DataFrame, value_column: str, ylabel: str) -> None:
    sources = sorted(frame["source"].unique())
    for index, source in enumerate(sources):
        subset = frame[(frame["source"] == source) & (frame["records"] >= MINIMUM_POINT_RECORDS)]
        axes.plot(subset["year"], subset[value_column], marker="o", color=SOURCE_COLORS[index % len(SOURCE_COLORS)], label=source)
    axes.set_xlabel("Year")
    axes.set_ylabel(ylabel)
    axes.legend(frameon=False)


def severity_by_source_year(tables: dict, directory: Path) -> FigureRecord:
    figure, axes = new_axes("Share of records in severity classes 3 and 4 by source and year", f"Points with at least {MINIMUM_POINT_RECORDS:,} records")
    source_lines(axes, tables["by_year_source"], "severity_3_4_pct", "Records in classes 3 and 4 (%)")
    name = "04_severity_3_4_by_source_year.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Severity 3 and 4 share by source and year", "Line chart per source of the share of records in severity classes 3 and 4.", "by_year_source.csv")


def records_by_source_year(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["by_year_source"]
    pivot = frame.pivot_table(index="year", columns="source", values="records", aggfunc="sum", fill_value=0)
    figure, axes = new_axes("Records per year by data source", "Coverage differs by source")
    bottom = np.zeros(len(pivot))
    labels = pivot.index.astype(int).astype(str)
    for index, source in enumerate(pivot.columns):
        axes.bar(labels, pivot[source], bottom=bottom, color=SOURCE_COLORS[index % len(SOURCE_COLORS)], label=source)
        bottom += pivot[source].to_numpy()
    axes.set_ylabel("Records")
    axes.yaxis.set_major_formatter(FuncFormatter(thousands))
    axes.legend(frameon=False)
    name = "05_records_by_source_year.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Records per year by data source", "Stacked bars of yearly record counts split by data source.", "by_year_source.csv")


def records_by_year_month(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["by_year_month"].copy()
    frame["period"] = pd.to_datetime(dict(year=frame["year"], month=frame["month"], day=1))
    figure, axes = new_axes("Recorded accidents per month", "One point per calendar month")
    axes.plot(frame["period"], frame["records"], color="#0072B2", linewidth=1.8)
    axes.set_ylabel("Records")
    axes.yaxis.set_major_formatter(FuncFormatter(thousands))
    name = "06_records_by_year_month.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Recorded accidents per month", "Line chart of monthly record counts over the dataset period.", "by_year_month.csv")


def hour_profile(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["by_hour_weekend"]
    figure, axes = new_axes("Start hour profile on weekdays and weekends", "Share of each group's records starting in each hour")
    for flag, label, color in ((False, "Weekdays", "#0072B2"), (True, "Weekends", "#D55E00")):
        subset = frame[frame["is_weekend"] == flag].sort_values("hour")
        if subset.empty:
            continue
        axes.plot(subset["hour"], 100 * subset["records"] / subset["records"].sum(), marker="o", color=color, label=label)
    axes.set_xticks(range(0, 24, 2))
    axes.set_xlabel("Start hour (local time as recorded)")
    axes.set_ylabel("Share of records (%)")
    axes.set_ylim(bottom=0)
    axes.legend(frameon=False)
    name = "07_hour_profile.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Start hour profile", "Line chart comparing hourly record shares on weekdays and weekends.", "by_hour_weekend.csv")


def records_by_weekday(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["by_weekday"].sort_values("day_of_week")
    figure, axes = new_axes("Recorded accidents by day of week", "All years")
    axes.bar(frame["day_name"], frame["records"], color="#0072B2")
    axes.set_ylabel("Records")
    axes.yaxis.set_major_formatter(FuncFormatter(thousands))
    name = "08_records_by_weekday.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Records by day of week", "Bar chart of record counts for each weekday.", "by_weekday.csv")


def top_states(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["by_state"].sort_values("records", ascending=False).head(15).iloc[::-1]
    figure, (left, right) = plt.subplots(1, 2, figsize=FIGURE_SIZE, sharey=True)
    figure.suptitle("Fifteen states with the most recorded accidents", fontsize=14, fontweight="bold", x=0.01, ha="left")
    left.barh(frame["state"], frame["records"], color="#0072B2")
    left.set_xlabel("Records (counts, not rates)")
    left.xaxis.set_major_formatter(FuncFormatter(thousands))
    right.barh(frame["state"], frame["severity_3_4_pct"], color="#E69F00")
    right.set_xlabel("Records in classes 3 and 4 (%)")
    for axes in (left, right):
        axes.spines[["top", "right"]].set_visible(False)
    name = "09_top_states.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Top 15 states by record count", "Paired horizontal bars of record counts and severity 3 and 4 shares for the fifteen largest states.", "by_state.csv")


def top_cities(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["by_city_top50"].head(15).iloc[::-1]
    figure, axes = new_axes("Fifteen cities with the most recorded accidents", "Counts of records, not rates")
    axes.barh(frame["city"] + ", " + frame["state"], frame["records"], color="#0072B2")
    axes.set_xlabel("Records")
    axes.xaxis.set_major_formatter(FuncFormatter(thousands))
    name = "10_top_cities.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Top 15 cities by record count", "Horizontal bars of record counts for the fifteen largest cities.", "by_city_top50.csv")


def weather_buckets(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["by_weather_bucket"].sort_values("records", ascending=True)
    figure, (left, right) = plt.subplots(1, 2, figsize=FIGURE_SIZE, sharey=True)
    figure.suptitle("Weather buckets: record counts and severity 3 and 4 share", fontsize=14, fontweight="bold", x=0.01, ha="left")
    left.barh(frame["weather_bucket"], frame["records"], color="#0072B2")
    left.set_xlabel("Records")
    left.xaxis.set_major_formatter(FuncFormatter(thousands))
    colors = ["#E69F00" if records >= 10000 else "#BBBBBB" for records in frame["records"]]
    right.barh(frame["weather_bucket"], frame["severity_3_4_pct"], color=colors)
    right.set_xlabel("Records in classes 3 and 4 (%), grey = fewer than 10,000 records")
    for axes in (left, right):
        axes.spines[["top", "right"]].set_visible(False)
    name = "11_weather_buckets.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Weather buckets", "Paired horizontal bars of record counts and severity 3 and 4 shares per weather bucket.", "by_weather_bucket.csv")


def top_weather_conditions(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["by_weather_condition_top30"].head(20).iloc[::-1]
    figure, axes = new_axes("Twenty most frequent recorded weather conditions", "Conditions as cleaned in Milestone 3")
    axes.barh(frame["weather_condition"], frame["records"], color="#0072B2")
    axes.set_xlabel("Records")
    axes.xaxis.set_major_formatter(FuncFormatter(thousands))
    name = "12_top_weather_conditions.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Top 20 weather conditions", "Horizontal bars of record counts for the twenty most frequent weather conditions.", "by_weather_condition_top30.csv")


def weather_histograms(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["weather_histograms"]
    variables = list(dict.fromkeys(frame["variable"]))
    figure, grid = plt.subplots(2, 3, figsize=(13, 7))
    figure.suptitle("Distribution of weather measurements", fontsize=14, fontweight="bold", x=0.01, ha="left")
    for axes, variable in zip(grid.flatten(), variables):
        subset = frame[frame["variable"] == variable].sort_values("bin_start")
        axes.bar(subset["bin_start"], subset["records"], width=subset["bin_width"].iloc[0] * 0.9, align="edge", color="#0072B2")
        axes.set_title(variable, fontsize=10, loc="left")
        axes.yaxis.set_major_formatter(FuncFormatter(thousands))
        axes.spines[["top", "right"]].set_visible(False)
    figure.text(0.01, 0.01, "Values beyond the plotted range are collected in the first and last bin. Missing values are excluded.", fontsize=8)
    name = "13_weather_histograms.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Weather measurement distributions", "Six histograms of temperature, humidity, pressure, visibility, wind speed and precipitation.", "weather_histograms.csv")


def severity_by_weather_band(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["weather_band_severity"]
    variables = list(dict.fromkeys(frame["variable"]))
    overall = tables["by_year"]["severity_3_4_pct"].mul(tables["by_year"]["records"]).sum() / tables["by_year"]["records"].sum()
    figure, grid = plt.subplots(2, 3, figsize=(13, 7))
    figure.suptitle("Share of records in classes 3 and 4 by measurement band", fontsize=14, fontweight="bold", x=0.01, ha="left")
    for axes, variable in zip(grid.flatten(), variables):
        subset = frame[(frame["variable"] == variable) & (frame["band"] != "Missing")].sort_values("band_order")
        colors = ["#E69F00" if records >= 10000 else "#BBBBBB" for records in subset["records"]]
        axes.bar(subset["band"], subset["severity_3_4_pct"], color=colors)
        axes.axhline(overall, color="#333333", linestyle="--", linewidth=1)
        axes.set_title(variable, fontsize=10, loc="left")
        axes.tick_params(axis="x", labelrotation=30, labelsize=7)
        axes.spines[["top", "right"]].set_visible(False)
    for axes in grid.flatten()[len(variables) :]:
        axes.set_visible(False)
    figure.text(0.01, 0.01, "Dashed line = overall share. Grey bars have fewer than 10,000 records. Differences are descriptive, not causal.", fontsize=8)
    name = "14_severity_by_weather_band.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Severity 3 and 4 share by weather band", "Bar panels of the share of records in classes 3 and 4 per measurement band with an overall reference line.", "weather_band_severity.csv")


def road_features(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["road_feature_severity"]
    rows = []
    for feature, group in frame.groupby("feature"):
        known = group[group["value"].isin(["True", "False"])]
        true_row = known[known["value"] == "True"]
        false_row = known[known["value"] == "False"]
        if true_row.empty or false_row.empty:
            continue
        rows.append(
            {
                "feature": feature,
                "present_share": 100 * true_row["records"].iloc[0] / known["records"].sum(),
                "when_present": true_row["severity_3_4_pct"].iloc[0],
                "when_absent": false_row["severity_3_4_pct"].iloc[0],
            }
        )
    table = pd.DataFrame(rows).sort_values("present_share")
    figure, (left, right) = plt.subplots(1, 2, figsize=(12, 6.5), sharey=True)
    figure.suptitle("Road features: how often present and severity 3 and 4 share", fontsize=14, fontweight="bold", x=0.01, ha="left")
    left.barh(table["feature"], table["present_share"], color="#0072B2")
    left.set_xlabel("Records with the feature present (%)")
    positions = np.arange(len(table))
    right.barh(positions + 0.2, table["when_present"], height=0.4, color="#E69F00", label="Feature present")
    right.barh(positions - 0.2, table["when_absent"], height=0.4, color="#56B4E9", label="Feature absent")
    right.set_yticks(positions)
    right.set_yticklabels(table["feature"])
    right.set_xlabel("Records in classes 3 and 4 (%)")
    right.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2)
    for axes in (left, right):
        axes.spines[["top", "right"]].set_visible(False)
    name = "15_road_features.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Road features", "Paired bars of presence frequency and severity 3 and 4 share with and without each road feature.", "road_feature_severity.csv")


def lighting(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["lighting_severity"]
    frame = frame[frame["lighting_column"] == "Sunrise_Sunset"].sort_values("records", ascending=False)
    figure, axes = new_axes("Severity mix by Sunrise_Sunset lighting value", "Share of each lighting group's records in each class")
    stacked_share(axes, frame, "value")
    axes.set_xticks(range(len(frame)))
    axes.set_xticklabels([f"{value}\n{records:,} records" for value, records in zip(frame["value"], frame["records"])])
    name = "16_lighting.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Severity mix by lighting", "Stacked bars of severity shares for each Sunrise_Sunset value.", "lighting_severity.csv")


def geo_density(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["geo_grid"].sort_values("records")
    figure, axes = new_axes("Geographic density of recorded accidents", "Start coordinates aggregated into 0.25 degree cells; colour = log10 of records", (12, 7))
    scatter = axes.scatter(frame["grid_lng"], frame["grid_lat"], c=np.log10(frame["records"]), s=5, cmap="viridis", marker="s", linewidths=0)
    axes.set_aspect(1.25)
    axes.set_xlabel("Longitude")
    axes.set_ylabel("Latitude")
    figure.colorbar(scatter, ax=axes, label="log10(records per cell)")
    name = "17_geo_density.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Geographic density", "Scatter of 0.25 degree grid cells coloured by log10 record count.", "geo_grid.csv")


def duration_bands(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["duration_band_severity"].sort_values("band_order")
    figure, axes = new_axes("Recorded duration by band", "Duration = End_Time minus Start_Time, known only after the event; descriptive use only")
    total = frame["records"].sum()
    bars = axes.bar(frame["band"], 100 * frame["records"] / total, color="#0072B2")
    for bar, records in zip(bars, frame["records"]):
        axes.annotate(f"{records:,}", (bar.get_x() + bar.get_width() / 2, bar.get_height()), ha="center", va="bottom", fontsize=8)
    axes.set_ylabel("Share of records with a valid duration (%)")
    axes.tick_params(axis="x", labelrotation=20)
    name = "18_duration_bands.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Duration bands", "Bar chart of the share of records in each duration band.", "duration_band_severity.csv")


def zero_distance(tables: dict, directory: Path) -> FigureRecord:
    figure, axes = new_axes("Share of records with zero affected distance", f"By source and year; points with at least {MINIMUM_POINT_RECORDS:,} records")
    source_lines(axes, tables["zero_distance_by_year_source"], "zero_distance_pct", "Records with Distance(mi) of zero (%)")
    name = "19_zero_distance.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Zero distance by source and year", "Line chart per source of the share of records with zero distance.", "zero_distance_by_year_source.csv")


def end_coordinates_missing(tables: dict, directory: Path) -> FigureRecord:
    figure, axes = new_axes("Share of records without end coordinates", f"By source and year; points with at least {MINIMUM_POINT_RECORDS:,} records")
    source_lines(axes, tables["end_coordinates_by_year_source"], "end_coordinates_missing_pct", "Records without End_Lat/End_Lng (%)")
    name = "20_end_coordinates_missing.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Missing end coordinates", "Line chart per source of the share of records without end coordinates.", "end_coordinates_by_year_source.csv")


def correlation_heatmap(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["numeric_correlation"]
    names = list(dict.fromkeys(list(frame["variable_a"]) + list(frame["variable_b"])))
    matrix = pd.DataFrame(np.nan, index=names, columns=names)
    for row in frame.itertuples():
        matrix.loc[row.variable_a, row.variable_b] = row.pearson_r
        matrix.loc[row.variable_b, row.variable_a] = row.pearson_r
    figure, axes = new_axes("Pearson correlation of numeric variables", "Pairwise, records with both values present", (10, 8.5))
    image = axes.imshow(matrix.to_numpy(dtype=float), cmap="RdBu_r", vmin=-1, vmax=1)
    axes.set_xticks(range(len(names)))
    axes.set_xticklabels(names, rotation=45, ha="right", fontsize=8)
    axes.set_yticks(range(len(names)))
    axes.set_yticklabels(names, fontsize=8)
    for row_index in range(len(names)):
        for column_index in range(len(names)):
            value = matrix.iloc[row_index, column_index]
            if pd.notna(value):
                text_color = "white" if abs(value) > 0.6 else "black"
                axes.text(column_index, row_index, f"{value:.2f}", ha="center", va="center", fontsize=6, color=text_color)
    figure.colorbar(image, ax=axes, label="Pearson r")
    name = "21_correlation_heatmap.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Correlation heatmap", "Heatmap of pairwise Pearson correlations between numeric variables.", "numeric_correlation.csv")


def association_strength(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["severity_association"].head(20).iloc[::-1]
    figure, axes = new_axes("Association of categorical variables with Severity", "Bias-corrected Cramer's V; orange = collection_process variable")
    colors = ["#D55E00" if role == "collection_process" else "#0072B2" for role in frame["role"]]
    axes.barh(frame["variable"], frame["cramers_v_corrected"], color=colors)
    axes.set_xlabel("Cramer's V (0 = no association, 1 = perfect)")
    name = "22_association_strength.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Association strength", "Horizontal bars of corrected Cramer's V between Severity and each categorical variable.", "severity_association.csv")


def state_year_heatmap(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["state_by_year"]
    top = frame.groupby("state")["records"].sum().sort_values(ascending=False).head(15).index
    pivot = frame[frame["state"].isin(top)].pivot_table(index="state", columns="year", values="records", aggfunc="sum", fill_value=0).loc[top]
    figure, axes = new_axes("Records by state and year (15 largest states)", "Colour = log10(records + 1)", (11, 7))
    image = axes.imshow(np.log10(pivot.to_numpy() + 1), cmap="viridis", aspect="auto")
    axes.set_xticks(range(len(pivot.columns)))
    axes.set_xticklabels(pivot.columns.astype(int))
    axes.set_yticks(range(len(pivot.index)))
    axes.set_yticklabels(pivot.index)
    figure.colorbar(image, ax=axes, label="log10(records + 1)")
    name = "23_state_year_heatmap.png"
    finish(figure, directory, name)
    return FigureRecord(name, "State by year heatmap", "Heatmap of record counts for the fifteen largest states by year.", "state_by_year.csv")


def weather_bucket_by_year(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["weather_bucket_by_year"]
    pivot = frame.pivot_table(index="year", columns="weather_bucket", values="share_within_year_pct", aggfunc="sum", fill_value=0)
    palette = plt.get_cmap("tab10")
    figure, axes = new_axes("Weather bucket mix by year", "Share of each year's records")
    bottom = np.zeros(len(pivot))
    labels = pivot.index.astype(int).astype(str)
    for index, bucket in enumerate(pivot.columns):
        axes.bar(labels, pivot[bucket], bottom=bottom, color=palette(index % 10), label=bucket)
        bottom += pivot[bucket].to_numpy()
    axes.set_ylabel("Share of records (%)")
    axes.legend(ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.1), frameon=False, fontsize=8)
    name = "24_weather_bucket_by_year.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Weather bucket mix by year", "Stacked bars of weather bucket shares per year.", "weather_bucket_by_year.csv")


def missing_by_year(tables: dict, directory: Path) -> FigureRecord:
    frame = tables["missing_by_year"]
    frame = frame[frame["records"] >= MINIMUM_POINT_RECORDS]
    columns = [name for name in frame.columns if name.endswith("_missing_pct") and name != "end_coordinates_missing_pct"]
    figure, axes = new_axes("Share of records with missing weather and lighting fields by year", f"Years with at least {MINIMUM_POINT_RECORDS:,} records")
    palette = plt.get_cmap("tab20")
    for index, column in enumerate(columns):
        axes.plot(frame["year"], frame[column], marker="o", markersize=3, color=palette(index % 20), label=column.replace("_missing_pct", ""))
    axes.set_ylabel("Missing (%)")
    axes.set_xlabel("Year")
    axes.legend(ncol=3, fontsize=7, frameon=False)
    name = "25_missing_by_year.png"
    finish(figure, directory, name)
    return FigureRecord(name, "Missingness by year", "Line chart of the share of missing values per weather and lighting field by year.", "missing_by_year.csv")


FIGURE_BUILDERS = (
    severity_distribution,
    records_by_year,
    severity_share_by_year,
    severity_by_source_year,
    records_by_source_year,
    records_by_year_month,
    hour_profile,
    records_by_weekday,
    top_states,
    top_cities,
    weather_buckets,
    top_weather_conditions,
    weather_histograms,
    severity_by_weather_band,
    road_features,
    lighting,
    geo_density,
    duration_bands,
    zero_distance,
    end_coordinates_missing,
    correlation_heatmap,
    association_strength,
    state_year_heatmap,
    weather_bucket_by_year,
    missing_by_year,
)


def render_figures(tables: dict, directory: Path) -> list[FigureRecord]:
    records = []
    for builder in FIGURE_BUILDERS:
        records.append(builder(tables, directory))
    return records
