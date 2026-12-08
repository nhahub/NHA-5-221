export interface HorizontalBarItem {
  label: string;
  value: number;
  display: string;
  tone?: string;
}

interface HorizontalBarsProps {
  items: HorizontalBarItem[];
  ariaLabel: string;
}

export function HorizontalBars({ items, ariaLabel }: HorizontalBarsProps) {
  const maxValue = Math.max(...items.map((item) => item.value), 1);
  return (
    <ul className="hbars" aria-label={ariaLabel}>
      {items.map((item) => (
        <li key={item.label} className="hbar-row">
          <span className="hbar-label">{item.label}</span>
          <span className="hbar-track" aria-hidden="true">
            <span
              className={item.tone ? `hbar-fill ${item.tone}` : "hbar-fill"}
              style={{ width: `${Math.max((item.value / maxValue) * 100, 0.5)}%` }}
            />
          </span>
          <span className="hbar-value">{item.display}</span>
        </li>
      ))}
    </ul>
  );
}
