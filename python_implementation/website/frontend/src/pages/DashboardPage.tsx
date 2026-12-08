import { useState } from "react";
import type { CountsRow } from "../api/types";
import { fetchAllStateCounts, fetchCounts, fetchGeography, fetchOverview, fetchPredictOptions } from "../api/client";
import { AsyncView } from "../components/AsyncView";
import { BarChart } from "../components/BarChart";
import { Card } from "../components/Card";
import { Filters } from "../components/Filters";
import { GeoMap } from "../components/GeoMap";
import { HorizontalBars } from "../components/HorizontalBars";
import { Icon } from "../components/Icons";
import { KpiCard } from "../components/KpiCard";
import { StateMap } from "../components/StateMap";
import { useAsync } from "../hooks/useAsync";
import { formatDate, formatInteger, formatPercent } from "../lib/format";
import { SEVERITY_LEVELS, sortRowsByKey, sumSeverityCounts } from "../lib/severity";

const YEARS: readonly number[] = [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023];
const TOP_STATE_COUNT = 10;

type MapView = "states" | "grid";

function topRows(rows: CountsRow[]): CountsRow[] {
  return [...rows].sort((left, right) => right.records - left.records);
}

export function DashboardPage() {
  const [year, setYear] = useState<number | undefined>(undefined);
  const [state, setState] = useState<string | undefined>(undefined);
  const [mapView, setMapView] = useState<MapView>("states");

  const options = useAsync(fetchPredictOptions, []);
  const overview = useAsync(fetchOverview, []);
  const yearly = useAsync(() => fetchCounts("year", { state }), [state]);
  const scoped = useAsync(() => fetchCounts("year", { year, state }), [year, state]);
  const hourly = useAsync(() => fetchCounts("hour", { year, state }), [year, state]);
  const stateCounts = useAsync(() => fetchAllStateCounts(year), [year]);
  const geography = useAsync(() => fetchGeography(year), [year]);

  const scopeText = [year ? `year ${year}` : "all years", state ? `state ${state}` : "all states"].join(", ");
  const stateOptions = options.data?.categories.state ?? [];
  const peakHour = hourly.data && hourly.data.rows.length > 0 ? `${String(sortRowsByKey(hourly.data.rows).reduce((best, row) => (row.records > best.records ? row : best)).key)}:00` : undefined;

  return (
    <div className="stack">
      <section className="hero">
        <h1>US Accidents Intelligence Platform</h1>
        <p className="hero-meta">
          Recorded traffic accidents across the United States, 2016–2023. Explore the data, predict the reported severity category, and ask the assistant.
        </p>
      </section>

      <Filters years={YEARS} states={stateOptions} year={year} state={state} onYearChange={setYear} onStateChange={setState} />

      <AsyncView state={scoped}>
        {(data) => {
          const totals = sumSeverityCounts(data.rows);
          const upperShare = data.denominator > 0 ? (totals[2] + totals[3]) / data.denominator : 0;
          return (
            <div className="kpi-grid">
              <KpiCard icon="database" label="Recorded accidents" value={formatInteger(data.denominator)} hint={`Selection: ${scopeText}`} />
              <KpiCard icon="alert" label="Severity 3 and 4 share" value={formatPercent(upperShare)} hint="Higher reported traffic impact" />
              <KpiCard icon="calendar" label="Period covered" value={`${formatDate(data.first_record)} to ${formatDate(data.last_record)}`} hint="First to last record" />
              <KpiCard icon="pin" label="States covered" value={state ? "1" : overview.data ? formatInteger(overview.data.states) : "…"} hint={state ? `Filtered to ${state}` : "Whole dataset"} />
            </div>
          );
        }}
      </AsyncView>

      <div className="grid-2">
        <Card variant="stat" title="Records by year" value={yearly.data ? formatInteger(yearly.data.denominator) : undefined} subtitle={state ? `State ${state}` : "All states"}>
          <AsyncView state={yearly} isEmpty={(data) => data.rows.length === 0}>
            {(data) => (
              <BarChart
                items={sortRowsByKey(data.rows).map((row) => ({ label: String(row.key), value: row.records }))}
                ariaLabel="Recorded accidents per year"
                valueFormatter={formatInteger}
              />
            )}
          </AsyncView>
        </Card>

        <Card variant="stat" title="Severity distribution" value={scoped.data && scoped.data.denominator > 0 ? formatPercent((sumSeverityCounts(scoped.data.rows)[2] + sumSeverityCounts(scoped.data.rows)[3]) / scoped.data.denominator) : undefined} subtitle="Severity 3 and 4">
          <AsyncView state={scoped} isEmpty={(data) => data.denominator === 0}>
            {(data) => {
              const totals = sumSeverityCounts(data.rows);
              return (
                <HorizontalBars
                  ariaLabel="Recorded accidents per severity category"
                  items={SEVERITY_LEVELS.map((level, index) => ({
                    label: `Category ${level}`,
                    value: totals[index],
                    display: `${formatInteger(totals[index])} (${formatPercent(totals[index] / data.denominator)})`,
                    tone: `sev-${level}`,
                  }))}
                />
              );
            }}
          </AsyncView>
        </Card>

        <Card variant="stat" title="Records by hour of day" value={peakHour} subtitle="Peak hour">
          <AsyncView state={hourly} isEmpty={(data) => data.rows.length === 0}>
            {(data) => (
              <BarChart
                items={sortRowsByKey(data.rows).map((row) => ({ label: String(row.key), value: row.records }))}
                ariaLabel="Recorded accidents per hour of the day"
                valueFormatter={formatInteger}
                labelEvery={3}
              />
            )}
          </AsyncView>
        </Card>

        <Card variant="stat" title="Top states" value={stateCounts.data && stateCounts.data.rows.length > 0 ? String(topRows(stateCounts.data.rows)[0].key) : undefined} subtitle={year ? `Year ${year}` : "All years"}>
          <AsyncView state={stateCounts} isEmpty={(data) => data.rows.length === 0}>
            {(data) => (
              <HorizontalBars
                ariaLabel="Recorded accidents for the ten states with the most records"
                items={topRows(data.rows).slice(0, TOP_STATE_COUNT).map((row) => ({
                  label: String(row.key),
                  value: row.records,
                  display: `${formatInteger(row.records)} (${formatPercent(row.share)})`,
                }))}
              />
            )}
          </AsyncView>
        </Card>
      </div>

      <Card variant="stat" title="Recorded accidents by state" subtitle={year ? `Year ${year}` : "All years"}>
        <div className="segmented" role="group" aria-label="Map view">
          <button type="button" aria-pressed={mapView === "states"} onClick={() => setMapView("states")}>
            State map
          </button>
          <button type="button" aria-pressed={mapView === "grid"} onClick={() => setMapView("grid")}>
            Density grid
          </button>
        </div>
        {mapView === "states" ? (
          <AsyncView state={stateCounts} isEmpty={(data) => data.rows.length === 0}>
            {(data) => <StateMap rows={data.rows} denominator={data.denominator} selectedState={state} onSelectState={setState} />}
          </AsyncView>
        ) : (
          <AsyncView state={geography} isEmpty={(data) => data.cells.length === 0}>
            {(data) => <GeoMap cells={data.cells} cellSize={data.cell_size_degrees} />}
          </AsyncView>
        )}
      </Card>

      <section className="quick" aria-label="Get started">
        <h3 className="heading-section">Get started</h3>
        <div className="dashed-panel">
          <a className="quick-cell" href="#predict">
            <Icon name="activity" size={22} />
            <span className="quick-title">Predict severity</span>
            <span className="muted small">Classify an accident record</span>
          </a>
          <a className="quick-cell" href="#assistant">
            <Icon name="message" size={22} />
            <span className="quick-title">Ask the assistant</span>
            <span className="muted small">Answers from verified results</span>
          </a>
          <a className="quick-cell" href="#methodology">
            <Icon name="book" size={22} />
            <span className="quick-title">Read the methodology</span>
            <span className="muted small">Data, model and limits</span>
          </a>
        </div>
      </section>

      <AsyncView state={scoped}>
        {(data) => <p className="notice">{data.note} A state or hour with more records is not necessarily more dangerous.</p>}
      </AsyncView>
    </div>
  );
}
