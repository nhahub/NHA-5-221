import { useState } from "react";
import { fetchModelInfo, fetchPredictOptions, postPrediction } from "../api/client";
import type { PredictResponse } from "../api/types";
import { AsyncView } from "../components/AsyncView";
import { Card } from "../components/Card";
import { PredictionForm } from "../components/PredictionForm";
import { PredictionResult } from "../components/PredictionResult";
import { useAsync } from "../hooks/useAsync";
import { toMessage } from "../lib/errors";
import { formatDecimal } from "../lib/format";
import { buildPredictionRequest, EMPTY_FORM } from "../lib/predictionRequest";
import type { PredictionFormState } from "../lib/predictionRequest";

export function PredictPage() {
  const options = useAsync(fetchPredictOptions, []);
  const modelInfo = useAsync(fetchModelInfo, []);
  const [form, setForm] = useState<PredictionFormState>(EMPTY_FORM);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [result, setResult] = useState<PredictResponse | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const submit = async () => {
    if (!options.data) {
      return;
    }
    const built = buildPredictionRequest(form, options.data);
    setErrors(built.errors);
    setSubmitError(null);
    if (!built.request) {
      return;
    }
    setSubmitting(true);
    try {
      setResult(await postPrediction(built.request));
    } catch (error) {
      setResult(null);
      setSubmitError(toMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="stack">
      <section className="hero">
        <h1>Severity category prediction</h1>
        <p className="hero-meta">
          Enter what is known when an accident is first reported. The model returns the dataset’s reported traffic-impact category (1 to 4). It is not injury or fatality risk and not a forecast that an accident will occur.
        </p>
      </section>

      <AsyncView state={modelInfo}>
        {(info) => {
          const test = info.split_metrics.find((metric) => metric.split === "test");
          return test ? (
            <p className="notice">
              On the held-out test period the model reaches macro F1 {formatDecimal(test.macro_f1)}, balanced accuracy {formatDecimal(test.balanced_accuracy)} and accuracy {formatDecimal(test.accuracy)}. Minority categories are predicted far less reliably than the majority category; see the Methodology page for per-category results.
            </p>
          ) : null;
        }}
      </AsyncView>

      <div className="grid-predict">
        <Card title="Accident details">
          <AsyncView state={options}>
            {(data) => (
              <PredictionForm options={data} form={form} errors={errors} submitting={submitting} onChange={setForm} onSubmit={() => void submit()} />
            )}
          </AsyncView>
        </Card>

        <Card title="Result">
          {submitError ? (
            <div className="state state-error" role="alert">
              {submitError}
            </div>
          ) : null}
          {result ? <PredictionResult result={result} /> : null}
          {!result && !submitError ? <div className="state">Fill in the form and choose Predict to see a result.</div> : null}
        </Card>
      </div>
    </div>
  );
}
