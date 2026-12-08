import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, buildQuery, describeErrorDetail, fetchCounts } from "./client";

async function captureError(promise: Promise<unknown>): Promise<unknown> {
  try {
    await promise;
    return null;
  } catch (error) {
    return error;
  }
}

function jsonResponse(body: unknown, status: number): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api client", () => {
  it("builds queries without empty values", () => {
    expect(buildQuery({ group_by: "state", year: undefined, limit: 5 })).toBe("?group_by=state&limit=5");
    expect(buildQuery({})).toBe("");
  });

  it("describes validation errors with the field name", () => {
    const detail = [{ loc: ["body", "latitude"], msg: "Input should be less than or equal to 49" }];
    expect(describeErrorDetail(detail)).toBe("latitude: Input should be less than or equal to 49");
  });

  it("returns parsed data on success", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ group_by: "state", rows: [] }, 200)));
    const data = await fetchCounts("state", { limit: 5 });
    expect(data.group_by).toBe("state");
  });

  it("raises a readable error when the API rejects a request", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(jsonResponse({ detail: "group_by must be one of year, state, hour" }, 422)));
    const error = await captureError(fetchCounts("weather"));
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(422);
    expect((error as ApiError).message).toContain("group_by must be one of");
  });

  it("reports an unreachable service", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const error = await captureError(fetchCounts("year"));
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(0);
    expect((error as ApiError).message).toContain("unreachable");
  });
});
