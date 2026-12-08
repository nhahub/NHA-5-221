import type {
  CountsFilters,
  CountsResponse,
  GeographyResponse,
  ModelInfo,
  OverviewResponse,
  PredictOptions,
  PredictRequest,
  PredictResponse,
} from "./types";

export const API_BASE = "/api";

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function describeErrorDetail(detail: unknown): string {
  if (typeof detail === "string") {
    return detail;
  }
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => {
      if (item && typeof item === "object") {
        const entry = item as { loc?: unknown[]; msg?: string };
        const field = Array.isArray(entry.loc)
          ? entry.loc.filter((part) => part !== "body").join(".")
          : "";
        const message = entry.msg ?? "invalid value";
        return field ? `${field}: ${message}` : message;
      }
      return String(item);
    });
    return messages.join("; ");
  }
  return "The request was rejected.";
}

export function buildQuery(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [name, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") {
      search.set(name, String(value));
    }
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

async function readErrorMessage(response: Response): Promise<string> {
  const fallback = `The service answered with status ${response.status}.`;
  try {
    const body = (await response.json()) as Record<string, unknown>;
    if ("detail" in body) {
      return describeErrorDetail(body.detail);
    }
    if (typeof body.message === "string") {
      return body.message;
    }
    if (typeof body.error === "string") {
      return body.error;
    }
    return fallback;
  } catch {
    return fallback;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, init);
  } catch {
    throw new ApiError("The analytics service is unreachable. Check that the API is running.", 0);
  }
  if (!response.ok) {
    throw new ApiError(await readErrorMessage(response), response.status);
  }
  return (await response.json()) as T;
}

export function fetchOverview(): Promise<OverviewResponse> {
  return request<OverviewResponse>("/analytics/overview");
}

export function fetchCounts(groupBy: string, filters: CountsFilters = {}): Promise<CountsResponse> {
  const query = buildQuery({
    group_by: groupBy,
    year: filters.year,
    state: filters.state,
    limit: filters.limit,
  });
  return request<CountsResponse>(`/analytics/counts${query}`);
}

export async function fetchAllStateCounts(year?: number): Promise<CountsResponse> {
  const limits = [100, 60, 50];
  let lastError: unknown = null;
  for (const limit of limits) {
    try {
      return await fetchCounts("state", { year, limit });
    } catch (error) {
      lastError = error;
      if (!(error instanceof ApiError) || error.status !== 422) {
        throw error;
      }
    }
  }
  throw lastError;
}

export function fetchGeography(year?: number): Promise<GeographyResponse> {
  return request<GeographyResponse>(`/analytics/geography${buildQuery({ year })}`);
}

export function fetchModelInfo(): Promise<ModelInfo> {
  return request<ModelInfo>("/model/info");
}

export function fetchPredictOptions(): Promise<PredictOptions> {
  return request<PredictOptions>("/predict/options");
}

export function postPrediction(body: PredictRequest): Promise<PredictResponse> {
  return request<PredictResponse>("/predict", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}
