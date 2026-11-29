import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cwd } from "node:process";
import { describe, expect, it } from "vitest";

const stylesDirectory = resolve(cwd(), "src/styles");
const appStyles = readFileSync(resolve(stylesDirectory, "app.css"), "utf8");
const analysisStyles = readFileSync(
  resolve(stylesDirectory, "analysis.css"),
  "utf8",
);
const intelligenceStyles = readFileSync(
  resolve(stylesDirectory, "intelligence.css"),
  "utf8",
);
const satelliteStyles = readFileSync(
  resolve(stylesDirectory, "satellite.css"),
  "utf8",
);
function rule(stylesheet, selector) {
  const lines = stylesheet.split(/\r?\n/);
  const selectorIndex = lines.findIndex((line) => {
    const trimmed = line.trim();
    return trimmed === `${selector} {` || trimmed === `${selector}{`;
  });
  expect(selectorIndex, `expected CSS rule for ${selector}`).toBeGreaterThan(
    -1,
  );

  const openingIndex = lines.findIndex(
    (line, index) => index >= selectorIndex && line.includes("{"),
  );
  const closingIndex = lines.findIndex(
    (line, index) => index > openingIndex && line.includes("}"),
  );
  expect(openingIndex).toBeGreaterThanOrEqual(selectorIndex);
  expect(closingIndex).toBeGreaterThan(openingIndex);
  return lines.slice(openingIndex + 1, closingIndex).join("\n");
}

describe("MapLibre container layout", () => {
  it("keeps the geospatial map host in a height-providing grid track", () => {
    const wrapper = rule(appStyles, ".map-canvas-wrap");
    const host = rule(appStyles, ".map-canvas");

    expect(wrapper).toContain("position: relative");
    expect(wrapper).toContain("display: grid");
    expect(wrapper).toContain("min-height: min(74vh, 880px)");
    expect(host).toContain("grid-area: map");
    expect(host).toContain("min-height: inherit");
  });

  it("gives the raster and satellite map hosts the same nonzero grid sizing", () => {
    const analysisWrapper = rule(analysisStyles, ".analysis-map");
    const analysisHost = rule(analysisStyles, ".analysis-map__canvas");
    const satelliteWrapper = rule(satelliteStyles, ".satellite-map-wrap");
    const satelliteHost = rule(satelliteStyles, ".satellite-map-canvas");

    expect(analysisWrapper).toContain("min-height: 27rem");
    expect(analysisWrapper).toContain("display: grid");
    expect(analysisHost).toContain("grid-area: map");
    expect(analysisHost).toContain("min-height: inherit");
    expect(satelliteWrapper).toContain("min-height: 390px");
    expect(satelliteWrapper).toContain("display: grid");
    expect(satelliteHost).toContain("grid-area: map");
    expect(satelliteHost).toContain("min-height: inherit");
    expect(satelliteStyles).toContain("min-height: 340px");
    expect(satelliteStyles).toContain("min-height: 300px");
  });

  it("keeps the sampling map's MapLibre host explicitly sized", () => {
    const samplingMap = rule(intelligenceStyles, ".sampling-map");

    expect(samplingMap).toContain("position: relative");
    expect(samplingMap).toContain("width: 100%");
    expect(samplingMap).toContain("min-width: 0");
    expect(samplingMap).toContain("min-height: 420px");
  });
});
