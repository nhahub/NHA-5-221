import type { PredictOptions, PredictRequest } from "../api/types";

export interface PredictionFormState {
  startTime: string;
  latitude: string;
  longitude: string;
  state: string;
  timezone: string;
  temperature: string;
  windChill: string;
  humidity: string;
  pressure: string;
  visibility: string;
  windSpeed: string;
  precipitation: string;
  windDirection: string;
  weather: string;
  sunriseSunset: string;
  civilTwilight: string;
  roadFeatures: string[];
}

export type NumericFormKey =
  | "latitude"
  | "longitude"
  | "temperature"
  | "windChill"
  | "humidity"
  | "pressure"
  | "visibility"
  | "windSpeed"
  | "precipitation";

export type NumericApiKey =
  | "latitude"
  | "longitude"
  | "temperature_f"
  | "wind_chill_f"
  | "humidity_percent"
  | "pressure_in"
  | "visibility_mi"
  | "wind_speed_mph"
  | "precipitation_in";

export interface NumericFieldSpec {
  formKey: NumericFormKey;
  apiKey: NumericApiKey;
  label: string;
  required: boolean;
  step: string;
}

export const NUMERIC_FIELDS: NumericFieldSpec[] = [
  { formKey: "latitude", apiKey: "latitude", label: "Latitude", required: true, step: "0.0001" },
  { formKey: "longitude", apiKey: "longitude", label: "Longitude", required: true, step: "0.0001" },
  { formKey: "temperature", apiKey: "temperature_f", label: "Temperature (°F)", required: false, step: "0.1" },
  { formKey: "windChill", apiKey: "wind_chill_f", label: "Wind chill (°F)", required: false, step: "0.1" },
  { formKey: "humidity", apiKey: "humidity_percent", label: "Humidity (%)", required: false, step: "1" },
  { formKey: "pressure", apiKey: "pressure_in", label: "Pressure (in)", required: false, step: "0.01" },
  { formKey: "visibility", apiKey: "visibility_mi", label: "Visibility (mi)", required: false, step: "0.1" },
  { formKey: "windSpeed", apiKey: "wind_speed_mph", label: "Wind speed (mph)", required: false, step: "0.1" },
  { formKey: "precipitation", apiKey: "precipitation_in", label: "Precipitation (in)", required: false, step: "0.01" },
];

export const EMPTY_FORM: PredictionFormState = {
  startTime: "",
  latitude: "",
  longitude: "",
  state: "",
  timezone: "",
  temperature: "",
  windChill: "",
  humidity: "",
  pressure: "",
  visibility: "",
  windSpeed: "",
  precipitation: "",
  windDirection: "Unavailable",
  weather: "Unavailable",
  sunriseSunset: "",
  civilTwilight: "",
  roadFeatures: [],
};

export const EXAMPLE_FORM: PredictionFormState = {
  startTime: "2022-11-15T17:30",
  latitude: "34.0522",
  longitude: "-118.2437",
  state: "CA",
  timezone: "US/Pacific",
  temperature: "68",
  windChill: "68",
  humidity: "55",
  pressure: "29.9",
  visibility: "10",
  windSpeed: "6",
  precipitation: "0",
  windDirection: "West",
  weather: "Clear",
  sunriseSunset: "Night",
  civilTwilight: "Day",
  roadFeatures: ["Traffic_Signal"],
};

export interface BuildResult {
  request: PredictRequest | null;
  errors: Record<string, string>;
}

export function normalizeStartTime(value: string): string | null {
  const trimmed = value.trim();
  if (trimmed === "") {
    return null;
  }
  const withSeconds = trimmed.length === 16 ? `${trimmed}:00` : trimmed;
  return Number.isNaN(Date.parse(withSeconds)) ? null : withSeconds;
}

function optionalText(value: string): string | null {
  return value.trim() === "" ? null : value;
}

export function buildPredictionRequest(form: PredictionFormState, options: PredictOptions): BuildResult {
  const errors: Record<string, string> = {};
  const numbers: Partial<Record<NumericApiKey, number | null>> = {};

  for (const spec of NUMERIC_FIELDS) {
    const raw = form[spec.formKey].trim();
    if (raw === "") {
      if (spec.required) {
        errors[spec.formKey] = `${spec.label} is required.`;
      }
      numbers[spec.apiKey] = null;
      continue;
    }
    const value = Number(raw);
    if (!Number.isFinite(value)) {
      errors[spec.formKey] = `${spec.label} must be a number.`;
      continue;
    }
    const range = options.numeric_ranges[spec.apiKey];
    if (range && (value < range.minimum || value > range.maximum)) {
      errors[spec.formKey] = `${spec.label} must be between ${range.minimum} and ${range.maximum}.`;
    }
    numbers[spec.apiKey] = value;
  }

  const startTime = normalizeStartTime(form.startTime);
  if (startTime === null) {
    errors.startTime = "Enter a valid start date and time.";
  }
  if (form.state === "") {
    errors.state = "Select a state.";
  }
  if (form.windDirection === "") {
    errors.windDirection = "Select a wind direction (use Unavailable if unknown).";
  }
  if (form.weather === "") {
    errors.weather = "Select a weather condition (use Unavailable if unknown).";
  }

  if (Object.keys(errors).length > 0 || startTime === null) {
    return { request: null, errors };
  }

  const request: PredictRequest = {
    start_time: startTime,
    latitude: numbers.latitude as number,
    longitude: numbers.longitude as number,
    state: form.state,
    timezone: optionalText(form.timezone),
    temperature_f: numbers.temperature_f ?? null,
    wind_chill_f: numbers.wind_chill_f ?? null,
    humidity_percent: numbers.humidity_percent ?? null,
    pressure_in: numbers.pressure_in ?? null,
    visibility_mi: numbers.visibility_mi ?? null,
    wind_speed_mph: numbers.wind_speed_mph ?? null,
    precipitation_in: numbers.precipitation_in ?? null,
    wind_direction: form.windDirection,
    weather: form.weather,
    sunrise_sunset: optionalText(form.sunriseSunset),
    civil_twilight: optionalText(form.civilTwilight),
    road_features: form.roadFeatures,
  };
  return { request, errors };
}
