import { Icon } from "./Icons";
import type { IconName } from "./Icons";

interface KpiCardProps {
  label: string;
  value: string;
  hint?: string;
  icon: IconName;
}

export function KpiCard({ label, value, hint, icon }: KpiCardProps) {
  return (
    <div className="kpi">
      <div className="kpi-tile">
        <Icon name={icon} size={22} />
      </div>
      <div className="kpi-text">
        <span className="heading-meta">{label}</span>
        <strong className="kpi-value">{value}</strong>
        {hint ? <span className="kpi-hint">{hint}</span> : null}
      </div>
    </div>
  );
}
