import { describe, expect, it } from "vitest";
import { formatInteger, formatPercent, niceCeiling } from "./format";

describe("format", () => {
  it("groups thousands", () => {
    expect(formatInteger(1741433)).toBe("1,741,433");
  });

  it("formats shares as percentages", () => {
    expect(formatPercent(0.22532922105161823)).toBe("22.5%");
  });

  it("rounds chart ceilings up to a readable value", () => {
    expect(niceCeiling(1741433)).toBe(2000000);
    expect(niceCeiling(0)).toBe(1);
    expect(niceCeiling(48)).toBe(50);
  });
});
