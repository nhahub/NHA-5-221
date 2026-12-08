import type { PredictResponse } from "../api/types";
import { formatPercent } from "../lib/format";
import { HorizontalBars } from "./HorizontalBars";

export function PredictionResult({ result }: { result: PredictResponse }) {
  const items = [...result.probabilities]
    .sort((left, right) => left.severity - right.severity)
    .map((entry) => ({
      label: `Category ${entry.severity}`,
      value: entry.probability,
      display: formatPercent(entry.probability, 1),
      tone: entry.severity === result.predicted_severity ? `sev-${entry.severity}` : "is-muted",
    }));

  return (
    <div className="result" aria-live="polite">
      <div className="result-headline">
        <span className="result-label">Predicted category</span>
        <strong className={`result-value sev-text-${result.predicted_severity}`}>{result.predicted_severity}</strong>
        <span className="muted">of 4</span>
      </div>
      <p>{result.interpretation}</p>
      <h3>Class probabilities</h3>
      <HorizontalBars items={items} ariaLabel="Predicted probability for each severity category" />
      <h3>How reliable is this category?</h3>
      <p>{result.reliability}</p>
      {result.imputed_fields.length > 0 ? (
        <p className="muted">Fields filled with training-period defaults: {result.imputed_fields.join(", ")}.</p>
      ) : null}
      <p className="notice">{result.disclaimer}</p>
      <p className="muted small">Model version: {result.model_version}</p>
    </div>
  );
}
