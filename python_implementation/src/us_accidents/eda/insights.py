from dataclasses import asdict, dataclass

import pandas as pd

MINIMUM_GROUP_RECORDS = 10000


@dataclass(frozen=True)
class Insight:
    insight_id: str
    topic: str
    statement: str
    evidence_table: str
    figure: str
    denominator: str
    calculation: str

    def as_dict(self) -> dict:
        return asdict(self)


def count_text(value) -> str:
    return f"{int(value):,}"


def percent_text(value) -> str:
    return f"{float(value):.2f}%"


def date_text(value) -> str:
    return str(value)[:10]


def large_groups(frame: pd.DataFrame, minimum: int = MINIMUM_GROUP_RECORDS) -> pd.DataFrame:
    return frame[frame["records"] >= minimum]


def interior_years(frame: pd.DataFrame, year_column: str = "year") -> pd.DataFrame:
    years = sorted(frame[year_column].unique())
    if len(years) <= 2:
        return frame
    return frame[frame[year_column].isin(years[1:-1])]


def dataset_scope(tables: dict) -> Insight | None:
    row = tables["overview"].iloc[0]
    if int(row["records"]) == 0:
        return None
    statement = (
        f"The processed file holds {count_text(row['records'])} accident records with start times from "
        f"{date_text(row['first_start'])} to {date_text(row['last_start'])}, across {count_text(row['states'])} states, "
        f"{count_text(row['counties'])} state-county pairs, {count_text(row['cities'])} state-city pairs and "
        f"{count_text(row['sources'])} data sources."
    )
    return Insight(
        "scope",
        "Coverage",
        statement,
        "overview.csv",
        "",
        "all records in the processed file",
        "count(*), min/max(Start_Time), count(DISTINCT) of State, State+County, State+City, Source",
    )


def severity_imbalance(tables: dict) -> Insight | None:
    frame = tables["severity_overall"]
    if frame.empty:
        return None
    majority = frame.loc[frame["records"].idxmax()]
    minority = frame.loc[frame["records"].idxmin()]
    shares = ", ".join(f"class {int(r.severity)}: {percent_text(r.share_pct)}" for r in frame.itertuples())
    ratio = majority["records"] / minority["records"]
    statement = (
        f"The reported-severity classes are strongly imbalanced ({shares}). Class {int(majority['severity'])} is "
        f"{ratio:,.1f} times as frequent as class {int(minority['severity'])}. Accuracy alone will therefore be a "
        f"misleading model metric."
    )
    return Insight(
        "severity_imbalance",
        "Target",
        statement,
        "severity_overall.csv",
        "01_severity_distribution.png",
        "all records",
        "records per Severity value divided by total records",
    )


def yearly_counts(tables: dict) -> Insight | None:
    frame = tables["by_year"]
    if len(frame) < 3:
        return None
    complete = interior_years(frame)
    peak = complete.loc[complete["records"].idxmax()]
    low = complete.loc[complete["records"].idxmin()]
    first_year = int(frame["year"].min())
    last_year = int(frame["year"].max())
    statement = (
        f"Among the calendar years that are fully inside the dataset window ({int(complete['year'].min())} to "
        f"{int(complete['year'].max())}), recorded counts range from {count_text(low['records'])} in {int(low['year'])} to "
        f"{count_text(peak['records'])} in {int(peak['year'])}. {first_year} and {last_year} are partial years. "
        f"Changes between years can reflect changes in data sources and collection coverage, not only changes in accident numbers."
    )
    return Insight(
        "yearly_counts",
        "Time",
        statement,
        "by_year.csv, by_year_source.csv",
        "02_records_by_year.png",
        "records per calendar year; first and last year excluded from the range as partial",
        "count(*) grouped by Year",
    )


def source_composition(tables: dict) -> Insight | None:
    sources = tables["by_source"]
    by_year_source = tables["by_year_source"]
    if sources.empty:
        return None
    total = sources["records"].sum()
    parts = []
    for row in sources.sort_values("records", ascending=False).itertuples():
        years = by_year_source[by_year_source["source"] == row.source]["year"]
        parts.append(
            f"{row.source} {percent_text(100 * row.records / total)} ({int(years.min())} to {int(years.max())}, "
            f"{percent_text(row.severity_3_4_pct)} of its records in classes 3 and 4)"
        )
    statement = (
        "Records come from different sources with different coverage periods and different severity mixes: "
        + "; ".join(parts)
        + ". Source acts as a data-collection proxy, so source-level differences must be separated from real patterns before modelling."
    )
    return Insight(
        "source_composition",
        "Sources",
        statement,
        "by_source.csv, by_year_source.csv",
        "05_records_by_source_year.png",
        "all records",
        "count(*) and share of Severity >= 3 grouped by Source; first and last Year per Source",
    )


def severity_shift_by_year(tables: dict) -> Insight | None:
    frame = large_groups(tables["by_year"])
    if len(frame) < 2:
        return None
    high = frame.loc[frame["severity_3_4_pct"].idxmax()]
    low = frame.loc[frame["severity_3_4_pct"].idxmin()]
    statement = (
        f"The share of records in severity classes 3 and 4 varies by year from {percent_text(low['severity_3_4_pct'])} in "
        f"{int(low['year'])} to {percent_text(high['severity_3_4_pct'])} in {int(high['year'])} (years with at least "
        f"{MINIMUM_GROUP_RECORDS:,} records). The label distribution is not stable over time, which a chronological holdout must respect."
    )
    return Insight(
        "severity_shift_by_year",
        "Target",
        statement,
        "by_year.csv",
        "03_severity_share_by_year.png",
        f"records per year, years with at least {MINIMUM_GROUP_RECORDS:,} records",
        "100 * count(Severity >= 3) / count(*) grouped by Year",
    )


def monthly_pattern(tables: dict) -> Insight | None:
    frame = interior_years(tables["by_year_month"])
    if frame.empty:
        return None
    monthly = frame.groupby("month")["records"].sum()
    if len(monthly) < 12:
        return None
    total = monthly.sum()
    top_month = int(monthly.idxmax())
    bottom_month = int(monthly.idxmin())
    names = {int(r.month): r.month_name for r in tables["by_month"].itertuples()}
    statement = (
        f"Using only the fully covered years {int(frame['year'].min())} to {int(frame['year'].max())}, {names.get(top_month, top_month)} has "
        f"the most recorded accidents ({percent_text(100 * monthly.max() / total)} of records) and {names.get(bottom_month, bottom_month)} "
        f"the fewest ({percent_text(100 * monthly.min() / total)}). Counts are not adjusted for the number of days or for traffic volume."
    )
    return Insight(
        "monthly_pattern",
        "Time",
        statement,
        "by_year_month.csv",
        "06_records_by_year_month.png",
        "records in fully covered years",
        "sum of count(*) by Month over years excluding the first and last year",
    )


def weekly_pattern(tables: dict) -> Insight | None:
    frame = tables["by_weekday"]
    if len(frame) < 7:
        return None
    total = frame["records"].sum()
    weekend = frame[frame["day_of_week"] >= 5]["records"].sum()
    busiest = frame.loc[frame["records"].idxmax()]
    statement = (
        f"{percent_text(100 * weekend / total)} of records start on a Saturday or Sunday, against 28.57% if records were spread evenly "
        f"over the week. {busiest['day_name']} has the most records ({percent_text(100 * busiest['records'] / total)})."
    )
    return Insight(
        "weekly_pattern",
        "Time",
        statement,
        "by_weekday.csv",
        "08_records_by_weekday.png",
        "all records",
        "count(*) by DayOfWeek (0 = Monday); weekend = DayOfWeek 5 and 6",
    )


def hourly_pattern(tables: dict) -> Insight | None:
    frame = tables["by_hour_weekend"]
    if frame.empty:
        return None
    parts = []
    for label, flag in (("weekdays", False), ("weekends", True)):
        subset = frame[frame["is_weekend"] == flag]
        if subset.empty:
            continue
        total = subset["records"].sum()
        top = subset.sort_values("records", ascending=False).head(3)
        hours = ", ".join(f"{int(r.hour):02d}:00 ({percent_text(100 * r.records / total)})" for r in top.itertuples())
        parts.append(f"on {label} the busiest start hours are {hours}")
    statement = (
        "; ".join(parts).capitalize()
        + ". Hours are the recorded local start hours; counts reflect when accidents were recorded, not when travel exposure is highest."
    )
    return Insight(
        "hourly_pattern",
        "Time",
        statement,
        "by_hour_weekend.csv",
        "07_hour_profile.png",
        "records on weekdays and on weekends separately",
        "count(*) by Hour within IsWeekend, divided by the records of that group",
    )


def state_concentration(tables: dict) -> Insight | None:
    frame = tables["by_state"].sort_values("records", ascending=False)
    if frame.empty:
        return None
    total = frame["records"].sum()
    top = frame.iloc[0]
    top_five = frame.head(5)
    names = ", ".join(top_five["state"])
    group_size = len(top_five)
    statement = (
        f"{top['state']} has the most recorded accidents ({count_text(top['records'])}, {percent_text(100 * top['records'] / total)}). "
        f"The {group_size} largest states ({names}) hold {percent_text(100 * top_five['records'].sum() / total)} of all records. "
        f"These are counts of records, not accident rates, and they do not show how often accidents happen per driver or per mile."
    )
    return Insight(
        "state_concentration",
        "Geography",
        statement,
        "by_state.csv",
        "09_top_states.png",
        "all records",
        "count(*) by State, ranked",
    )


def city_concentration(tables: dict) -> Insight | None:
    concentration = tables["city_concentration"]
    cities = tables["by_city_top50"]
    if concentration.empty or cities.empty:
        return None
    lookup = {int(r.top_cities): r for r in concentration.itertuples()}
    top_city = cities.iloc[0]
    parts = [f"{percent_text(lookup[n].share_of_records_with_city_pct)} in the {n:,} largest state-city pairs" for n in (10, 100, 1000) if n in lookup]
    total_cities = int(concentration.iloc[0]["total_cities"])
    statement = (
        f"{top_city['city']}, {top_city['state']} has the most recorded accidents ({count_text(top_city['records'])}). "
        f"Among records with a city, {'; '.join(parts)} (of {count_text(total_cities)} state-city pairs in total). Counts are not rates."
    )
    return Insight(
        "city_concentration",
        "Geography",
        statement,
        "by_city_top50.csv, city_concentration.csv",
        "10_top_cities.png",
        "records with a non-null City",
        "cumulative share of count(*) by State+City ranked by records",
    )


def weather_buckets(tables: dict) -> Insight | None:
    frame = tables["by_weather_bucket"]
    if frame.empty:
        return None
    total = frame["records"].sum()
    shares = {r.weather_bucket: 100 * r.records / total for r in frame.itertuples()}
    large = large_groups(frame)
    large = large[large["weather_bucket"] != "Unavailable"]
    parts = (
        f"Clear {percent_text(shares.get('Clear', 0))} and Cloudy {percent_text(shares.get('Cloudy', 0))} together account for "
        f"{percent_text(shares.get('Clear', 0) + shares.get('Cloudy', 0))} of records; the weather condition is unavailable for "
        f"{percent_text(shares.get('Unavailable', 0))}."
    )
    if len(large) >= 2:
        high = large.loc[large["severity_3_4_pct"].idxmax()]
        low = large.loc[large["severity_3_4_pct"].idxmin()]
        parts += (
            f" Among buckets with at least {MINIMUM_GROUP_RECORDS:,} records, the share in classes 3 and 4 is highest for "
            f"{high['weather_bucket']} ({percent_text(high['severity_3_4_pct'])}) and lowest for {low['weather_bucket']} "
            f"({percent_text(low['severity_3_4_pct'])}). Counts are not adjusted for how often each "
            f"condition occurs, so they do not establish weather as a cause."
        )
    return Insight(
        "weather_buckets",
        "Weather",
        parts,
        "by_weather_bucket.csv",
        "11_weather_buckets.png",
        "all records; severity comparison limited to buckets above the minimum size",
        "count(*) and share of Severity >= 3 by Weather_Bucket",
    )


def weather_bands(tables: dict) -> Insight | None:
    frame = large_groups(tables["weather_band_severity"])
    frame = frame[frame["band"] != "Missing"]
    if frame.empty:
        return None
    parts = []
    for variable, group in frame.groupby("variable", sort=False):
        if len(group) < 2:
            continue
        high = group.loc[group["severity_3_4_pct"].idxmax()]
        parts.append(f"{variable}: highest in '{high['band']}' ({percent_text(high['severity_3_4_pct'])})")
    if not parts:
        return None
    statement = (
        "The share of records in classes 3 and 4 by measurement band (bands with at least "
        f"{MINIMUM_GROUP_RECORDS:,} records): " + "; ".join(parts) + ". These are descriptive differences between groups of records, not causal effects."
    )
    return Insight(
        "weather_bands",
        "Weather",
        statement,
        "weather_band_severity.csv",
        "14_severity_by_weather_band.png",
        "records with a non-null measurement, per band",
        "share of Severity >= 3 by fixed measurement band",
    )


def road_features(tables: dict) -> Insight | None:
    frame = tables["road_feature_severity"]
    rows = []
    for feature, group in frame.groupby("feature"):
        true_row = group[group["value"] == "True"]
        false_row = group[group["value"] == "False"]
        if true_row.empty or false_row.empty:
            continue
        true_row = true_row.iloc[0]
        false_row = false_row.iloc[0]
        if true_row["records"] < MINIMUM_GROUP_RECORDS or false_row["records"] < MINIMUM_GROUP_RECORDS:
            continue
        total = group["records"].sum()
        rows.append(
            {
                "feature": feature,
                "share": 100 * true_row["records"] / total,
                "difference": true_row["severity_3_4_pct"] - false_row["severity_3_4_pct"],
            }
        )
    if not rows:
        return None
    table = pd.DataFrame(rows)
    common = table.sort_values("share", ascending=False).head(3)
    higher = table.loc[table["difference"].idxmax()]
    lower = table.loc[table["difference"].idxmin()]
    common_text = ", ".join(f"{r.feature} ({percent_text(r.share)})" for r in common.itertuples())
    statement = (
        f"The most frequently flagged road features are {common_text}. Comparing records where a feature is present with records where it is "
        f"absent, the share in classes 3 and 4 is {higher['difference']:+.2f} percentage points for {higher['feature']} (largest increase) and "
        f"{lower['difference']:+.2f} points for {lower['feature']} (largest decrease). Features with fewer than {MINIMUM_GROUP_RECORDS:,} "
        f"records in either group are omitted. Features can occur together and are not independent of each other."
    )
    return Insight(
        "road_features",
        "Road",
        statement,
        "road_feature_severity.csv",
        "15_road_features.png",
        "records where the feature is known (True or False)",
        "share of records with the feature True; difference in share of Severity >= 3 between True and False",
    )


def lighting(tables: dict) -> Insight | None:
    frame = tables["lighting_severity"]
    frame = frame[frame["lighting_column"] == "Sunrise_Sunset"]
    if frame.empty:
        return None
    total = frame["records"].sum()
    parts = [
        f"{r.value}: {percent_text(100 * r.records / total)} of records, {percent_text(r.severity_3_4_pct)} in classes 3 and 4"
        for r in frame.sort_values("records", ascending=False).itertuples()
    ]
    statement = "By the Sunrise_Sunset lighting field, " + "; ".join(parts) + ". Counts are not adjusted for how much travel happens in each lighting condition."
    return Insight(
        "lighting",
        "Time",
        statement,
        "lighting_severity.csv",
        "16_lighting.png",
        "all records",
        "count(*) and share of Severity >= 3 by Sunrise_Sunset",
    )


def end_coordinates(tables: dict) -> Insight | None:
    frame = tables["end_coordinates_by_year_source"]
    if frame.empty:
        return None
    by_source = frame.groupby("source")[["records", "end_coordinates_missing"]].sum()
    by_source["pct"] = 100 * by_source["end_coordinates_missing"] / by_source["records"]
    overall = 100 * frame["end_coordinates_missing"].sum() / frame["records"].sum()
    parts = ", ".join(f"{name} {percent_text(row.pct)}" for name, row in by_source.iterrows())
    statement = (
        f"End coordinates are missing for {percent_text(overall)} of all records ({parts} by source). Missingness differs by data source. End coordinates describe "
        f"where the incident ended and are treated as post-report information until Milestone 5 decides otherwise."
    )
    return Insight(
        "end_coordinates",
        "Quality",
        statement,
        "end_coordinates_by_year_source.csv",
        "20_end_coordinates_missing.png",
        "all records",
        "share of End_Coordinates_Missing by Source",
    )


def duration(tables: dict) -> Insight | None:
    frame = tables["duration_by_severity"]
    bands = tables["duration_band_severity"]
    overall = frame[frame["severity"] == "All"]
    if overall.empty or bands.empty:
        return None
    row = overall.iloc[0]
    by_severity = ", ".join(
        f"class {r.severity}: {r.median:.0f} min" for r in frame[frame["severity"] != "All"].itertuples()
    )
    last_band = bands.sort_values("band_order").iloc[-1]
    total = bands["records"].sum()
    statement = (
        f"Recorded duration (End_Time minus Start_Time) has a median of {row['median']:.0f} minutes, a 95th percentile of {row['p95']:.0f} and a "
        f"99th percentile of {row['p99']:.0f}; medians by class are {by_severity}. {percent_text(100 * last_band['records'] / total)} of records "
        f"last '{last_band['band']}'. Duration is known only after the event and is analysed here descriptively; it is excluded from the early-report model."
    )
    return Insight(
        "duration",
        "Duration",
        statement,
        "duration_by_severity.csv, duration_band_severity.csv",
        "18_duration_bands.png",
        "records with a valid duration (End_Time not before Start_Time)",
        "quantile_cont(Duration_min) overall and by Severity; share by fixed duration band",
    )


def distance_zero(tables: dict) -> Insight | None:
    frame = tables["distance_by_severity"]
    by_group = tables["zero_distance_by_year_source"]
    overall = frame[frame["severity"] == "All"]
    if overall.empty or by_group.empty:
        return None
    row = overall.iloc[0]
    by_source = by_group.groupby("source")[["records", "zero_distance"]].sum()
    by_source["pct"] = 100 * by_source["zero_distance"] / by_source["records"]
    parts = ", ".join(f"{name} {percent_text(r.pct)}" for name, r in by_source.iterrows())
    statement = (
        f"{percent_text(row['zero_distance_pct'])} of records have an affected road distance of zero ({parts} by source). The share differs "
        f"between sources, which is consistent with a source-specific recording convention that needs checking before zero is read as a measurement. The median non-zero "
        f"distance is {row['median_nonzero']:.2f} miles."
    )
    return Insight(
        "distance_zero",
        "Quality",
        statement,
        "distance_by_severity.csv, zero_distance_by_year_source.csv",
        "19_zero_distance.png",
        "records with a non-null Distance(mi)",
        "share of Distance(mi) < 0.0001 by Source and Year",
    )


def association_strength(tables: dict) -> Insight | None:
    frame = tables["severity_association"]
    if frame.empty:
        return None
    top = frame.head(5)
    parts = ", ".join(f"{r.variable} ({r.cramers_v_corrected:.3f}, {r.role})" for r in top.itertuples())
    statement = (
        f"Measured by bias-corrected Cramer's V against Severity, the five most associated categorical variables are {parts}. Variables labelled "
        f"collection_process describe how the record was produced, not the accident, so a strong association there may point to data-collection effects. "
        f"Associations are descriptive and do not show cause."
    )
    return Insight(
        "association_strength",
        "Relationships",
        statement,
        "severity_association.csv",
        "22_association_strength.png",
        "all records",
        "bias-corrected Cramer's V (Bergsma) from the category-by-severity contingency table",
    )


def correlations(tables: dict) -> Insight | None:
    frame = tables["numeric_correlation"].dropna(subset=["pearson_r"])
    frame = frame[frame["variable_a"] != frame["variable_b"]]
    if frame.empty:
        return None
    severity_rows = frame[(frame["variable_a"] == "Severity") | (frame["variable_b"] == "Severity")].copy()
    severity_rows["abs_r"] = severity_rows["pearson_r"].abs()
    strongest = severity_rows.sort_values("abs_r", ascending=False).head(3)
    parts = ", ".join(
        f"{r.variable_b if r.variable_a == 'Severity' else r.variable_a} (r = {r.pearson_r:+.3f})" for r in strongest.itertuples()
    )
    statement = (
        f"The numeric measurements with the strongest linear correlation to Severity are {parts}. Pearson correlation measures linear association "
        f"only and is sensitive to extreme values."
    )
    return Insight(
        "correlations",
        "Relationships",
        statement,
        "numeric_correlation.csv",
        "21_correlation_heatmap.png",
        "records with both values non-null, per pair",
        "Pearson correlation computed with DuckDB corr()",
    )


def same_event(tables: dict) -> Insight | None:
    frame = tables["same_event_severity"]
    if frame.empty or len(frame) < 2:
        return None
    total = frame["records"].sum()
    flagged = frame[frame["flag_same_event_other_id"]].iloc[0]
    others = frame[~frame["flag_same_event_other_id"]].iloc[0]
    statement = (
        f"{percent_text(100 * flagged['records'] / total)} of records ({count_text(flagged['records'])}) share their start time, location, end time "
        f"and description with a record that has a different ID. {percent_text(flagged['severity_3_4_pct'])} of them are in classes 3 and 4 against "
        f"{percent_text(others['severity_3_4_pct'])} of the others. Milestone 5 decides how these records are handled in the train and test splits."
    )
    return Insight(
        "same_event",
        "Quality",
        statement,
        "same_event_severity.csv",
        "",
        "all records",
        "count(*) and share of Severity >= 3 by Flag_Same_Event_Other_ID",
    )


def missingness_trend(tables: dict) -> Insight | None:
    frame = large_groups(tables["missing_by_year"], 1000)
    if len(frame) < 2:
        return None
    column = "precipitation_missing_pct"
    high = frame.loc[frame[column].idxmax()]
    low = frame.loc[frame[column].idxmin()]
    statement = (
        f"Missing precipitation readings range from {percent_text(low[column])} of records in {int(low['year'])} to {percent_text(high[column])} in "
        f"{int(high['year'])}. Missingness of weather fields changes over time, so missing indicators are kept as feature candidates and imputers are fitted on training data only."
    )
    return Insight(
        "missingness_trend",
        "Quality",
        statement,
        "missing_by_year.csv",
        "25_missing_by_year.png",
        "records per year",
        "share of Precipitation_Missing by Year",
    )


INSIGHT_BUILDERS = (
    dataset_scope,
    severity_imbalance,
    yearly_counts,
    source_composition,
    severity_shift_by_year,
    monthly_pattern,
    weekly_pattern,
    hourly_pattern,
    state_concentration,
    city_concentration,
    weather_buckets,
    weather_bands,
    road_features,
    lighting,
    end_coordinates,
    duration,
    distance_zero,
    association_strength,
    correlations,
    same_event,
    missingness_trend,
)


def build_insights(tables: dict) -> list[Insight]:
    insights = []
    for builder in INSIGHT_BUILDERS:
        insight = builder(tables)
        if insight is not None:
            insights.append(insight)
    return insights
