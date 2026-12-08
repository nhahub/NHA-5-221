import { describe, expect, it } from "vitest";
import { colorAt, fipsToAbbreviation, geometryToPath, gradientCss, scaleUnit, valueExtent } from "./choropleth";

describe("choropleth helpers", () => {
  it("maps FIPS codes to state abbreviations", () => {
    expect(fipsToAbbreviation("06")).toBe("CA");
    expect(fipsToAbbreviation(6)).toBe("CA");
    expect(fipsToAbbreviation("11")).toBe("DC");
    expect(fipsToAbbreviation("72")).toBeNull();
    expect(fipsToAbbreviation(undefined)).toBeNull();
  });

  it("scales values to the unit range with a square-root curve", () => {
    expect(scaleUnit(0, 0, 100)).toBe(0);
    expect(scaleUnit(100, 0, 100)).toBe(1);
    expect(scaleUnit(25, 0, 100)).toBe(0.5);
    expect(scaleUnit(500, 0, 100)).toBe(1);
    expect(scaleUnit(5, 5, 5)).toBe(1);
  });

  it("interpolates the colour ramp between its stops", () => {
    expect(colorAt(0)).toBe("rgb(22, 53, 42)");
    expect(colorAt(0.7)).toBe("rgb(62, 207, 142)");
    expect(colorAt(1)).toBe("rgb(185, 246, 217)");
    expect(colorAt(-3)).toBe("rgb(22, 53, 42)");
    expect(colorAt(0.525)).toBe("rgb(47, 165, 113)");
  });

  it("builds a legend gradient from the same stops", () => {
    expect(gradientCss()).toContain("linear-gradient(to right, rgb(22, 53, 42) 0%");
    expect(gradientCss()).toContain("rgb(185, 246, 217) 100%");
  });

  it("finds the value extent", () => {
    expect(valueExtent([5, 2, 9])).toEqual({ min: 2, max: 9 });
    expect(valueExtent([])).toBeNull();
  });

  it("converts projected polygons to SVG path data", () => {
    const polygon = { type: "Polygon", coordinates: [[[0, 0], [10, 0], [10, 10.04], [0, 0]]] };
    expect(geometryToPath(polygon)).toBe("M0,0L10,0L10,10L0,0Z");
    const multi = { type: "MultiPolygon", coordinates: [[[[0, 0], [1, 1], [0, 1]]], [[[5, 5], [6, 6], [5, 6]]]] };
    expect(geometryToPath(multi)).toBe("M0,0L1,1L0,1ZM5,5L6,6L5,6Z");
    expect(geometryToPath({ type: "Point", coordinates: [1, 2] })).toBe("");
  });
});
