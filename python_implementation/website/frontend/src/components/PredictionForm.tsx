import type { FormEvent } from "react";
import type { PredictOptions } from "../api/types";
import { EXAMPLE_FORM, EMPTY_FORM, NUMERIC_FIELDS } from "../lib/predictionRequest";
import type { NumericApiKey, PredictionFormState } from "../lib/predictionRequest";

interface PredictionFormProps {
  options: PredictOptions;
  form: PredictionFormState;
  errors: Record<string, string>;
  submitting: boolean;
  onChange: (form: PredictionFormState) => void;
  onSubmit: () => void;
}

interface SelectFieldProps {
  id: string;
  label: string;
  value: string;
  values: string[];
  error?: string;
  optionalLabel?: string;
  onChange: (value: string) => void;
}

function SelectField({ id, label, value, values, error, optionalLabel, onChange }: SelectFieldProps) {
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <select id={id} value={value} aria-invalid={error ? true : undefined} aria-describedby={error ? `${id}-error` : undefined} onChange={(event) => onChange(event.target.value)}>
        {optionalLabel ? <option value="">{optionalLabel}</option> : <option value="">Select…</option>}
        {values.map((item) => (
          <option key={item} value={item}>
            {item}
          </option>
        ))}
      </select>
      {error ? (
        <span className="field-error" id={`${id}-error`}>
          {error}
        </span>
      ) : null}
    </div>
  );
}

export function PredictionForm({ options, form, errors, submitting, onChange, onSubmit }: PredictionFormProps) {
  const update = (changes: Partial<PredictionFormState>) => onChange({ ...form, ...changes });

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault();
    onSubmit();
  };

  const toggleRoadFeature = (feature: string) => {
    const selected = form.roadFeatures.includes(feature)
      ? form.roadFeatures.filter((item) => item !== feature)
      : [...form.roadFeatures, feature];
    update({ roadFeatures: selected });
  };

  const rangeHint = (apiKey: NumericApiKey) => {
    const range = options.numeric_ranges[apiKey];
    return range ? `${range.minimum} to ${range.maximum}` : undefined;
  };

  const renderNumeric = (keys: string[]) =>
    NUMERIC_FIELDS.filter((spec) => keys.includes(spec.formKey)).map((spec) => {
      const id = `field-${spec.formKey}`;
      const error = errors[spec.formKey];
      const hint = rangeHint(spec.apiKey);
      return (
        <div className="field" key={spec.formKey}>
          <label htmlFor={id}>
            {spec.label}
            {spec.required ? null : <span className="optional"> optional</span>}
          </label>
          <input
            id={id}
            type="number"
            inputMode="decimal"
            step={spec.step}
            value={form[spec.formKey]}
            aria-invalid={error ? true : undefined}
            aria-describedby={`${id}-hint`}
            onChange={(event) => update({ [spec.formKey]: event.target.value } as Partial<PredictionFormState>)}
          />
          <span className={error ? "field-error" : "field-hint"} id={`${id}-hint`}>
            {error ?? (hint ? `Allowed: ${hint}` : "")}
          </span>
        </div>
      );
    });

  return (
    <form className="form" onSubmit={handleSubmit} noValidate>
      <fieldset>
        <legend>When and where</legend>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="field-start-time">Accident start time</label>
            <input
              id="field-start-time"
              type="datetime-local"
              value={form.startTime}
              aria-invalid={errors.startTime ? true : undefined}
              aria-describedby={errors.startTime ? "field-start-time-error" : undefined}
              onChange={(event) => update({ startTime: event.target.value })}
            />
            {errors.startTime ? (
              <span className="field-error" id="field-start-time-error">
                {errors.startTime}
              </span>
            ) : null}
          </div>
          <SelectField id="field-state" label="State" value={form.state} values={options.categories.state ?? []} error={errors.state} onChange={(value) => update({ state: value })} />
          {renderNumeric(["latitude", "longitude"])}
          <SelectField id="field-timezone" label="Time zone (optional)" value={form.timezone} values={options.categories.timezone ?? []} optionalLabel="Not provided" onChange={(value) => update({ timezone: value })} />
        </div>
      </fieldset>

      <fieldset>
        <legend>Weather at the time</legend>
        <div className="form-grid">
          {renderNumeric(["temperature", "windChill", "humidity", "pressure", "visibility", "windSpeed", "precipitation"])}
          <SelectField id="field-wind-direction" label="Wind direction" value={form.windDirection} values={options.categories.wind_direction ?? []} error={errors.windDirection} onChange={(value) => update({ windDirection: value })} />
          <SelectField id="field-weather" label="Weather condition" value={form.weather} values={options.categories.weather ?? []} error={errors.weather} onChange={(value) => update({ weather: value })} />
        </div>
      </fieldset>

      <fieldset>
        <legend>Light conditions</legend>
        <div className="form-grid">
          <SelectField id="field-sunrise-sunset" label="Sunrise / sunset (optional)" value={form.sunriseSunset} values={options.categories.sunrise_sunset ?? []} optionalLabel="Not provided" onChange={(value) => update({ sunriseSunset: value })} />
          <SelectField id="field-civil-twilight" label="Civil twilight (optional)" value={form.civilTwilight} values={options.categories.civil_twilight ?? []} optionalLabel="Not provided" onChange={(value) => update({ civilTwilight: value })} />
        </div>
      </fieldset>

      <fieldset>
        <legend>Road features nearby</legend>
        <div className="checkbox-grid">
          {options.road_features.map((feature) => (
            <label className="checkbox" key={feature}>
              <input type="checkbox" checked={form.roadFeatures.includes(feature)} onChange={() => toggleRoadFeature(feature)} />
              <span>{feature.replace(/_/g, " ")}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <div className="form-actions">
        <button type="submit" className="button button-primary" disabled={submitting}>
          {submitting ? "Predicting…" : "Predict severity category"}
        </button>
        <button type="button" className="button button-raised" onClick={() => onChange(EXAMPLE_FORM)}>
          Load example
        </button>
        <button type="button" className="button button-raised" onClick={() => onChange(EMPTY_FORM)}>
          Clear
        </button>
      </div>
    </form>
  );
}
