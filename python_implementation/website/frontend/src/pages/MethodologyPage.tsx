import { fetchModelInfo, fetchOverview } from "../api/client";
import { AsyncView } from "../components/AsyncView";
import { Card } from "../components/Card";
import { useAsync } from "../hooks/useAsync";
import { formatDate, formatDecimal, formatInteger } from "../lib/format";

export function MethodologyPage() {
  const overview = useAsync(fetchOverview, []);
  const modelInfo = useAsync(fetchModelInfo, []);

  return (
    <div className="stack">
      <section className="hero">
        <h1>Methodology and limitations</h1>
        <p className="hero-meta">How the data, the model and the assistant work, and what their results can and cannot tell you.</p>
      </section>

      <Card title="Dataset">
        <p>
          The platform uses the US Accidents dataset created by Sobhan Moosavi, published on Kaggle. It contains records of traffic accidents across the United States.
        </p>
        <AsyncView state={overview}>
          {(data) => (
            <ul>
              <li>Records analysed: {formatInteger(data.records)}</li>
              <li>First record: {formatDate(data.first_record)}; last record: {formatDate(data.last_record)}</li>
              <li>States and the District of Columbia present: {formatInteger(data.states)}; cities: {formatInteger(data.cities)}</li>
            </ul>
          )}
        </AsyncView>
        <p>
          The dataset is distributed under a non-commercial, share-alike attribution licence. Check the current licence on Kaggle before redistributing the data or deploying this platform commercially.
        </p>
      </Card>

      <Card title="What the target means">
        <p>
          Severity (1 to 4) is the reported impact of an accident on traffic. It is not a label for injuries or deaths, and the model does not predict whether an accident will happen: every record in the data is an accident that already occurred.
        </p>
      </Card>

      <Card title="Reading the analytics">
        <ul>
          <li>Counts are recorded accident records, not risk or rates. Without exposure data such as traffic volume, a place or hour with more records is not shown to be more dangerous.</li>
          <li>Changes between years can reflect changes in data sources and collection coverage as well as real changes.</li>
          <li>Unknown or unavailable values stay distinct from valid values and are never silently treated as “no”.</li>
          <li>Associations between weather or road features and severity are not causal effects.</li>
        </ul>
      </Card>

      <Card title="Prediction model">
        <AsyncView state={modelInfo}>
          {(info) => {
            const testClasses = info.class_metrics.filter((metric) => metric.split === "test");
            return (
              <div className="stack">
                <p>
                  Model version <code>{info.model_version}</code>. Target: {info.target}. Selection rule: {info.selection_rule}.
                </p>
                <h3>Performance by evaluation period</h3>
                <div className="table-scroll">
                  <table className="table">
                    <thead>
                      <tr>
                        <th scope="col">Split</th>
                        <th scope="col" className="numeric">Records</th>
                        <th scope="col" className="numeric">Macro F1</th>
                        <th scope="col" className="numeric">Weighted F1</th>
                        <th scope="col" className="numeric">Balanced accuracy</th>
                        <th scope="col" className="numeric">Accuracy</th>
                      </tr>
                    </thead>
                    <tbody>
                      {info.split_metrics.map((metric) => (
                        <tr key={metric.split}>
                          <th scope="row">{metric.split}</th>
                          <td className="numeric">{formatInteger(metric.records)}</td>
                          <td className="numeric">{formatDecimal(metric.macro_f1)}</td>
                          <td className="numeric">{formatDecimal(metric.weighted_f1)}</td>
                          <td className="numeric">{formatDecimal(metric.balanced_accuracy)}</td>
                          <td className="numeric">{formatDecimal(metric.accuracy)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <h3>Test-period results by severity category</h3>
                <div className="table-scroll">
                  <table className="table">
                    <thead>
                      <tr>
                        <th scope="col">Category</th>
                        <th scope="col" className="numeric">Records</th>
                        <th scope="col" className="numeric">Predicted</th>
                        <th scope="col" className="numeric">Precision</th>
                        <th scope="col" className="numeric">Recall</th>
                        <th scope="col" className="numeric">F1</th>
                      </tr>
                    </thead>
                    <tbody>
                      {testClasses.map((metric) => (
                        <tr key={metric.severity}>
                          <th scope="row">{metric.severity}</th>
                          <td className="numeric">{formatInteger(metric.support)}</td>
                          <td className="numeric">{formatInteger(metric.predicted)}</td>
                          <td className="numeric">{formatDecimal(metric.precision)}</td>
                          <td className="numeric">{formatDecimal(metric.recall)}</td>
                          <td className="numeric">{formatDecimal(metric.f1)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p>
                  The classes are highly imbalanced, so accuracy alone is misleading. Precision and recall for the minority categories show how often each category is correctly flagged and found.
                </p>
                <h3>Inputs available at report time</h3>
                <p>
                  The model uses only information known when an accident is first reported: <span className="muted">{info.features.join(", ")}</span>. End time, duration, severity labels, identifiers and the data source are excluded to prevent leakage.
                </p>
                <p className="notice">{info.limitations}</p>
              </div>
            );
          }}
        </AsyncView>
      </Card>

      <Card title="Assistant">
        <ul>
          <li>Numerical answers come from fixed, read-only analytics endpoints. The assistant has no database or SQL access.</li>
          <li>Predictions come from the saved model through the same prediction endpoint as the form.</li>
          <li>Messages are handled by an n8n workflow and a language-model provider. Do not enter personal data.</li>
        </ul>
      </Card>
    </div>
  );
}
