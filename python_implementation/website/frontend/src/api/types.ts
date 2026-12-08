export interface CountsRow {
  key: string | number;
  records: number;
  share: number;
  severity_1: number;
  severity_2: number;
  severity_3: number;
  severity_4: number;
}

export interface CountsResponse {
  group_by: string;
  filters: Record<string, string | number>;
  denominator: number;
  first_record: string;
  last_record: string;
  total_groups: number;
  rows: CountsRow[];
  note: string;
}

export interface OverviewResponse {
  filters: Record<string, string | number>;
  records: number;
  states: number;
  cities: number;
  severity_3_4_records: number;
  severity_3_4_share: number;
  first_record: string;
  last_record: string;
  note: string;
}

export interface GeographyCell {
  latitude: number;
  longitude: number;
  records: number;
}

export interface GeographyResponse {
  filters: Record<string, string | number>;
  cell_size_degrees: number;
  cells: GeographyCell[];
  note: string;
}

export interface NumericRange {
  minimum: number;
  maximum: number;
}

export interface PredictOptions {
  categories: Record<string, string[]>;
  numeric_ranges: Record<string, NumericRange>;
  road_features: string[];
  nullable_fields: string[];
}

export interface PredictRequest {
  start_time: string;
  latitude: number;
  longitude: number;
  state: string;
  timezone: string | null;
  temperature_f: number | null;
  wind_chill_f: number | null;
  humidity_percent: number | null;
  pressure_in: number | null;
  visibility_mi: number | null;
  wind_speed_mph: number | null;
  precipitation_in: number | null;
  wind_direction: string;
  weather: string;
  sunrise_sunset: string | null;
  civil_twilight: string | null;
  road_features: string[];
}

export interface ProbabilityEntry {
  severity: number;
  probability: number;
}

export interface PredictResponse {
  predicted_severity: number;
  interpretation: string;
  probabilities: ProbabilityEntry[];
  model_version: string;
  imputed_fields: string[];
  reliability: string;
  disclaimer: string;
}

export interface SplitMetric {
  split: string;
  records: number;
  classes_present: string;
  macro_f1: number;
  weighted_f1: number;
  balanced_accuracy: number;
  accuracy: number;
}

export interface ClassMetric {
  split: string;
  severity: number;
  support: number;
  predicted: number;
  precision: number;
  recall: number;
  f1: number;
}

export interface ModelInfo {
  model_version: string;
  target: string;
  features: string[];
  selection_rule: string;
  split_metrics: SplitMetric[];
  class_metrics: ClassMetric[];
  limitations: string;
}

export interface CountsFilters {
  year?: number;
  state?: string;
  limit?: number;
}
