import { formatCompact, niceCeiling } from "../lib/format";

export interface BarItem {
  label: string;
  value: number;
}

interface BarChartProps {
  items: BarItem[];
  ariaLabel: string;
  valueFormatter: (value: number) => string;
  labelEvery?: number;
}

const WIDTH = 640;
const HEIGHT = 280;
const MARGIN = { top: 14, right: 10, bottom: 30, left: 52 };
const TICK_COUNT = 4;

export function BarChart({ items, ariaLabel, valueFormatter, labelEvery = 1 }: BarChartProps) {
  const innerWidth = WIDTH - MARGIN.left - MARGIN.right;
  const innerHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
  const maxValue = niceCeiling(Math.max(...items.map((item) => item.value), 0));
  const slot = innerWidth / Math.max(items.length, 1);
  const barWidth = slot * 0.68;
  const ticks = Array.from({ length: TICK_COUNT + 1 }, (_, index) => (maxValue / TICK_COUNT) * index);

  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={ariaLabel}>
        {ticks.map((tick) => {
          const y = MARGIN.top + innerHeight - (tick / maxValue) * innerHeight;
          return (
            <g key={tick}>
              <line className="grid-line" x1={MARGIN.left} x2={WIDTH - MARGIN.right} y1={y} y2={y} />
              <text className="axis-label" x={MARGIN.left - 8} y={y + 4} textAnchor="end">
                {formatCompact(tick)}
              </text>
            </g>
          );
        })}
        {items.map((item, index) => {
          const height = (item.value / maxValue) * innerHeight;
          const x = MARGIN.left + slot * index + (slot - barWidth) / 2;
          const y = MARGIN.top + innerHeight - height;
          return (
            <g key={item.label}>
              <rect className="bar" x={x} y={y} width={barWidth} height={height} rx={3}>
                <title>{`${item.label}: ${valueFormatter(item.value)}`}</title>
              </rect>
              {index % labelEvery === 0 ? (
                <text className="axis-label" x={x + barWidth / 2} y={HEIGHT - 10} textAnchor="middle">
                  {item.label}
                </text>
              ) : null}
            </g>
          );
        })}
      </svg>
      <figcaption className="visually-hidden">
        {items.map((item) => `${item.label}: ${valueFormatter(item.value)}`).join(", ")}
      </figcaption>
    </figure>
  );
}
