import { describe, expect, it } from "vitest";
import type { CountsRow } from "../api/types";
import { sortRowsByKey, sumSeverityCounts } from "./severity";

const rows: CountsRow[] = [
  { key: "2017", records: 10, share: 0.5, severity_1: 1, severity_2: 6, severity_3: 2, severity_4: 1 },
  { key: "2016", records: 10, share: 0.5, severity_1: 0, severity_2: 7, severity_3: 3, severity_4: 0 },
];

describe("severity helpers", () => {
  it("sums every severity category", () => {
    expect(sumSeverityCounts(rows)).toEqual([1, 13, 5, 1]);
  });

  it("sorts rows numerically by key", () => {
    expect(sortRowsByKey(rows).map((row) => row.key)).toEqual(["2016", "2017"]);
  });
});
