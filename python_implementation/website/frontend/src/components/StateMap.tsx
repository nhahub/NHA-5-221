import { useRef, useState } from "react";
import type { CountsRow } from "../api/types";
import { colorAt, gradientCss, NO_DATA_FILL, scaleUnit, valueExtent } from "../lib/choropleth";
import { formatInteger, formatPercent } from "../lib/format";
import { MAP_HEIGHT, MAP_WIDTH, STATE_SHAPES } from "../lib/stateGeometry";

interface StateMapProps {
  rows: CountsRow[];
  denominator: number;
  selectedState: string | undefined;
  onSelectState: (state: string | undefined) => void;
}

interface Tooltip {
  abbreviation: string;
  x: number;
  y: number;
}

export function StateMap({ rows, denominator, selectedState, onSelectState }: StateMapProps) {
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const [tooltip, setTooltip] = useState<Tooltip | null>(null);

  const rowsByState = new Map<string, CountsRow>(rows.map((row) => [String(row.key), row]));
  const extent = valueExtent(rows.map((row) => row.records));
  const names = new Map(STATE_SHAPES.map((shape) => [shape.abbreviation, shape.name]));
  const sortedRows = [...rows].sort((left, right) => right.records - left.records);

  const highlighted = STATE_SHAPES.filter(
    (shape) => shape.abbreviation === selectedState || shape.abbreviation === tooltip?.abbreviation,
  );
  const tooltipRow = tooltip ? rowsByState.get(tooltip.abbreviation) : undefined;
  const wrapperWidth = wrapperRef.current?.clientWidth ?? 0;
  const flip = tooltip !== null && wrapperWidth > 0 && tooltip.x > wrapperWidth * 0.65;

  const updateTooltip = (abbreviation: string, clientX: number, clientY: number) => {
    const box = wrapperRef.current?.getBoundingClientRect();
    if (box) {
      setTooltip({ abbreviation, x: clientX - box.left, y: clientY - box.top });
    }
  };

  return (
    <div className="statemap">
      <div className="statemap-canvas" ref={wrapperRef} onMouseLeave={() => setTooltip(null)}>
        <svg
          viewBox={`0 0 ${MAP_WIDTH} ${MAP_HEIGHT}`}
          role="img"
          aria-label="Choropleth map of the United States showing recorded accidents per state; darker green means fewer records and brighter green means more"
        >
          {STATE_SHAPES.map((shape) => {
            const row = rowsByState.get(shape.abbreviation);
            const fill = row && extent ? colorAt(scaleUnit(row.records, extent.min, extent.max)) : NO_DATA_FILL;
            return (
              <path
                key={shape.abbreviation}
                d={shape.path}
                fill={fill}
                className={row ? "state-shape" : "state-shape is-empty"}
                onMouseEnter={(event) => updateTooltip(shape.abbreviation, event.clientX, event.clientY)}
                onMouseMove={(event) => updateTooltip(shape.abbreviation, event.clientX, event.clientY)}
                onClick={() => {
                  if (row) {
                    onSelectState(selectedState === shape.abbreviation ? undefined : shape.abbreviation);
                  }
                }}
              />
            );
          })}
          {highlighted.map((shape) => (
            <path
              key={`outline-${shape.abbreviation}`}
              d={shape.path}
              className={shape.abbreviation === selectedState ? "state-outline is-selected" : "state-outline"}
              pointerEvents="none"
            />
          ))}
        </svg>
        {tooltip ? (
          <div
            className="map-tooltip"
            role="status"
            style={{ left: flip ? undefined : tooltip.x + 14, right: flip ? wrapperWidth - tooltip.x + 14 : undefined, top: tooltip.y + 14 }}
          >
            <strong>{names.get(tooltip.abbreviation) ?? tooltip.abbreviation}</strong>
            {tooltipRow ? (
              <>
                <span>{formatInteger(tooltipRow.records)} records</span>
                <span className="muted">{formatPercent(denominator > 0 ? tooltipRow.records / denominator : 0)} of selection</span>
              </>
            ) : (
              <span className="muted">No records in this dataset</span>
            )}
          </div>
        ) : null}
      </div>

      {extent ? (
        <div className="map-legend">
          <div className="map-legend-scale">
            <span className="map-legend-value">{formatInteger(extent.min)}</span>
            <span className="map-legend-bar" style={{ background: gradientCss() }} aria-hidden="true" />
            <span className="map-legend-value">{formatInteger(extent.max)}</span>
          </div>
          <div className="map-legend-notes">
            <span className="map-legend-nodata">
              <span className="map-swatch" aria-hidden="true" />
              No records
            </span>
            <span className="muted small">Colour uses a square-root scale so smaller states stay visible. Click a state to filter the dashboard.</span>
          </div>
        </div>
      ) : null}

      <details>
        <summary>All states as a table</summary>
        <div className="table-scroll">
          <table className="table">
            <thead>
              <tr>
                <th scope="col">State</th>
                <th scope="col" className="numeric">
                  Records
                </th>
                <th scope="col" className="numeric">
                  Share
                </th>
              </tr>
            </thead>
            <tbody>
              {sortedRows.map((row) => (
                <tr key={String(row.key)}>
                  <th scope="row">{names.get(String(row.key)) ?? String(row.key)}</th>
                  <td className="numeric">{formatInteger(row.records)}</td>
                  <td className="numeric">{formatPercent(row.share)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}
