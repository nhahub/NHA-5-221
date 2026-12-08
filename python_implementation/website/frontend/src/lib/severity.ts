import type { CountsRow } from "../api/types";

export const SEVERITY_LEVELS = [1, 2, 3, 4] as const;

export type SeverityLevel = (typeof SEVERITY_LEVELS)[number];

export function severityRecords(row: CountsRow, level: SeverityLevel): number {
  switch (level) {
    case 1:
      return row.severity_1;
    case 2:
      return row.severity_2;
    case 3:
      return row.severity_3;
    default:
      return row.severity_4;
  }
}

export function sumSeverityCounts(rows: CountsRow[]): number[] {
  return SEVERITY_LEVELS.map((level) =>
    rows.reduce((total, row) => total + severityRecords(row, level), 0),
  );
}

export function sortRowsByKey(rows: CountsRow[]): CountsRow[] {
  return [...rows].sort((left, right) => Number(left.key) - Number(right.key));
}
