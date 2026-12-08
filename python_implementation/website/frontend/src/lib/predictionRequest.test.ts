import { describe, expect, it } from "vitest";
import type { PredictOptions } from "../api/types";
import { buildPredictionRequest, EMPTY_FORM, EXAMPLE_FORM, normalizeStartTime } from "./predictionRequest";

const options: PredictOptions = {
  categories: { state: ["CA", "TX"] },
  numeric_ranges: {
    latitude: { minimum: 24.5548, maximum: 49.002201 },
    longitude: { minimum: -124.623833, maximum: -67.113167 },
    humidity_percent: { minimum: 1, maximum: 100 },
  },
  road_features: ["Traffic_Signal"],
  nullable_fields: ["timezone"],
};

describe("buildPredictionRequest", () => {
  it("maps the example form to the API field names", () => {
    const result = buildPredictionRequest(EXAMPLE_FORM, options);
    expect(result.errors).toEqual({});
    expect(result.request?.start_time).toBe("2022-11-15T17:30:00");
    expect(result.request?.temperature_f).toBe(68);
    expect(result.request?.road_features).toEqual(["Traffic_Signal"]);
    expect(result.request?.timezone).toBe("US/Pacific");
  });

  it("reports missing required fields", () => {
    const result = buildPredictionRequest(EMPTY_FORM, options);
    expect(result.request).toBeNull();
    expect(Object.keys(result.errors).sort()).toEqual(["latitude", "longitude", "startTime", "state"]);
  });

  it("rejects values outside the documented range", () => {
    const result = buildPredictionRequest({ ...EXAMPLE_FORM, latitude: "80", humidity: "101" }, options);
    expect(result.request).toBeNull();
    expect(result.errors.latitude).toContain("between");
    expect(result.errors.humidity).toContain("between");
  });

  it("sends null for optional fields left empty", () => {
    const result = buildPredictionRequest({ ...EXAMPLE_FORM, windChill: "", timezone: "", civilTwilight: "" }, options);
    expect(result.request?.wind_chill_f).toBeNull();
    expect(result.request?.timezone).toBeNull();
    expect(result.request?.civil_twilight).toBeNull();
  });

  it("normalizes browser date-time values", () => {
    expect(normalizeStartTime("2022-11-15T17:30")).toBe("2022-11-15T17:30:00");
    expect(normalizeStartTime("")).toBeNull();
    expect(normalizeStartTime("not a date")).toBeNull();
  });
});
