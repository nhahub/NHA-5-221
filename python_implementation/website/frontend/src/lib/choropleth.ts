export const STATE_FIPS: Readonly<Record<string, string>> = {
  "01": "AL",
  "02": "AK",
  "04": "AZ",
  "05": "AR",
  "06": "CA",
  "08": "CO",
  "09": "CT",
  "10": "DE",
  "11": "DC",
  "12": "FL",
  "13": "GA",
  "15": "HI",
  "16": "ID",
  "17": "IL",
  "18": "IN",
  "19": "IA",
  "20": "KS",
  "21": "KY",
  "22": "LA",
  "23": "ME",
  "24": "MD",
  "25": "MA",
  "26": "MI",
  "27": "MN",
  "28": "MS",
  "29": "MO",
  "30": "MT",
  "31": "NE",
  "32": "NV",
  "33": "NH",
  "34": "NJ",
  "35": "NM",
  "36": "NY",
  "37": "NC",
  "38": "ND",
  "39": "OH",
  "40": "OK",
  "41": "OR",
  "42": "PA",
  "44": "RI",
  "45": "SC",
  "46": "SD",
  "47": "TN",
  "48": "TX",
  "49": "UT",
  "50": "VT",
  "51": "VA",
  "53": "WA",
  "54": "WV",
  "55": "WI",
  "56": "WY",
};

export function fipsToAbbreviation(id: string | number | undefined): string | null {
  if (id === undefined) {
    return null;
  }
  const code = String(id).padStart(2, "0");
  return STATE_FIPS[code] ?? null;
}

export type Position = number[];

export interface PathGeometry {
  type: string;
  coordinates?: unknown;
}

function formatPoint(point: Position): string {
  return `${Math.round(point[0] * 10) / 10},${Math.round(point[1] * 10) / 10}`;
}

function ringToPath(ring: Position[], closed: boolean): string {
  if (ring.length === 0) {
    return "";
  }
  const segments = ring.map((point, index) => `${index === 0 ? "M" : "L"}${formatPoint(point)}`);
  return `${segments.join("")}${closed ? "Z" : ""}`;
}

export function geometryToPath(geometry: PathGeometry): string {
  const coordinates = geometry.coordinates;
  switch (geometry.type) {
    case "Polygon":
      return (coordinates as Position[][]).map((ring) => ringToPath(ring, true)).join("");
    case "MultiPolygon":
      return (coordinates as Position[][][])
        .map((polygon) => polygon.map((ring) => ringToPath(ring, true)).join(""))
        .join("");
    case "LineString":
      return ringToPath(coordinates as Position[], false);
    case "MultiLineString":
      return (coordinates as Position[][]).map((line) => ringToPath(line, false)).join("");
    default:
      return "";
  }
}

export interface ColorStop {
  at: number;
  rgb: readonly [number, number, number];
}

export const COLOR_STOPS: readonly ColorStop[] = [
  { at: 0, rgb: [22, 53, 42] },
  { at: 0.35, rgb: [31, 122, 83] },
  { at: 0.7, rgb: [62, 207, 142] },
  { at: 1, rgb: [185, 246, 217] },
];

export const NO_DATA_FILL = "#242424";
export const SCALE_EXPONENT = 0.5;

export function scaleUnit(value: number, min: number, max: number, exponent = SCALE_EXPONENT): number {
  if (max <= min) {
    return 1;
  }
  const clamped = Math.min(Math.max(value, min), max);
  return Math.pow((clamped - min) / (max - min), exponent);
}

export function colorAt(unit: number): string {
  const position = Math.min(Math.max(unit, 0), 1);
  let lower = COLOR_STOPS[0];
  let upper = COLOR_STOPS[COLOR_STOPS.length - 1];
  for (let index = 0; index < COLOR_STOPS.length - 1; index += 1) {
    if (position >= COLOR_STOPS[index].at && position <= COLOR_STOPS[index + 1].at) {
      lower = COLOR_STOPS[index];
      upper = COLOR_STOPS[index + 1];
      break;
    }
  }
  const span = upper.at - lower.at;
  const mix = span === 0 ? 0 : (position - lower.at) / span;
  const channels = lower.rgb.map((channel, index) => Math.round(channel + (upper.rgb[index] - channel) * mix));
  return `rgb(${channels[0]}, ${channels[1]}, ${channels[2]})`;
}

export function gradientCss(): string {
  const steps = COLOR_STOPS.map((stop) => `${colorAt(stop.at)} ${Math.round(stop.at * 100)}%`);
  return `linear-gradient(to right, ${steps.join(", ")})`;
}

export interface ValueExtent {
  min: number;
  max: number;
}

export function valueExtent(values: number[]): ValueExtent | null {
  if (values.length === 0) {
    return null;
  }
  return { min: Math.min(...values), max: Math.max(...values) };
}
