import type { GeographyCell } from "../api/types";
import { formatInteger } from "../lib/format";

interface GeoMapProps {
  cells: GeographyCell[];
  cellSize: number;
}

const LONGITUDE_MIN = -125;
const LONGITUDE_MAX = -66;
const LATITUDE_MIN = 24;
const LATITUDE_MAX = 50;
const SCALE = 16;
const WIDTH = (LONGITUDE_MAX - LONGITUDE_MIN + 1) * SCALE;
const HEIGHT = (LATITUDE_MAX - LATITUDE_MIN) * SCALE;
const TOP_CELL_COUNT = 8;

export function GeoMap({ cells, cellSize }: GeoMapProps) {
  const maxRecords = Math.max(...cells.map((cell) => cell.records), 1);
  const logMax = Math.log(1 + maxRecords);
  const topCells = [...cells].sort((left, right) => right.records - left.records).slice(0, TOP_CELL_COUNT);

  return (
    <div className="geo">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`Density map of recorded accidents on a ${cellSize} degree grid across the contiguous United States`}
      >
        <rect className="geo-background" x={0} y={0} width={WIDTH} height={HEIGHT} rx={8} />
        {cells.map((cell) => {
          const x = (cell.longitude - LONGITUDE_MIN) * SCALE;
          const y = (LATITUDE_MAX - cell.latitude - cellSize) * SCALE;
          const intensity = 0.12 + 0.88 * (Math.log(1 + cell.records) / logMax);
          return (
            <rect
              key={`${cell.latitude}:${cell.longitude}`}
              className="geo-cell"
              x={x}
              y={y}
              width={cellSize * SCALE}
              height={cellSize * SCALE}
              fillOpacity={intensity}
            >
              <title>{`${cell.latitude}°, ${cell.longitude}°: ${formatInteger(cell.records)} records`}</title>
            </rect>
          );
        })}
      </svg>
      <div className="geo-legend">
        <span>Fewer records</span>
        <span className="geo-gradient" aria-hidden="true" />
        <span>More records (log scale)</span>
      </div>
      <details>
        <summary>Busiest grid cells</summary>
        <table className="table">
          <thead>
            <tr>
              <th scope="col">Cell south-west corner</th>
              <th scope="col" className="numeric">
                Records
              </th>
            </tr>
          </thead>
          <tbody>
            {topCells.map((cell) => (
              <tr key={`${cell.latitude}:${cell.longitude}`}>
                <td>{`${cell.latitude}°, ${cell.longitude}°`}</td>
                <td className="numeric">{formatInteger(cell.records)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  );
}
