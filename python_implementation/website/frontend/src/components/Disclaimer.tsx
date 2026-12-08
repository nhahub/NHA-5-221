import { Icon } from "./Icons";

interface DisclaimerProps {
  onDismiss: () => void;
}

export function Disclaimer({ onDismiss }: DisclaimerProps) {
  return (
    <aside className="floating-card" aria-label="Reading the results">
      <div className="floating-card-inner">
        <button type="button" className="button button-tiny button-ghost floating-close" onClick={onDismiss} aria-label="Dismiss notice">
          <Icon name="close" size={14} />
        </button>
        <p className="floating-title">Severity is not injury risk</p>
        <p className="floating-text">
          Categories describe reported traffic impact. Counts are recorded accidents, not risk or rates.
        </p>
        <div className="floating-actions">
          <a className="button button-tiny button-primary" href="#methodology" onClick={onDismiss}>
            Methodology
          </a>
          <button type="button" className="button button-tiny button-raised" onClick={onDismiss}>
            Dismiss
          </button>
        </div>
      </div>
    </aside>
  );
}
