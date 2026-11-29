import { describe, expect, it } from "vitest";
import { classifyAnalysisMapError } from "./analysis-map-errors";

describe("Environmental Layers map error classification", () => {
  it("reports raster source failures separately before style loading completes", () => {
    expect(
      classifyAnalysisMapError(
        {
          sourceId: "analysis-raster",
          error: { message: "Raster tile request returned 503" },
        },
        false,
      ),
    ).toMatchObject({ kind: "raster" });
  });

  it("recognizes raster tile URL errors when MapLibre omits sourceId", () => {
    expect(
      classifyAnalysisMapError(
        {
          error: {
            message:
              "Failed to load /api/v1/environmental-datasets/id/tiles/8/1/2",
          },
        },
        false,
      ),
    ).toMatchObject({ kind: "raster" });
  });

  it("keeps real style startup errors classified as basemap failures", () => {
    expect(
      classifyAnalysisMapError(
        { error: { message: "Style request failed" } },
        false,
      ),
    ).toMatchObject({ kind: "basemap" });
  });

  it("ignores recoverable style warnings after startup", () => {
    expect(
      classifyAnalysisMapError(
        { sourceId: "openfreemap", error: { message: "Non-fatal warning" } },
        true,
      ),
    ).toBeNull();
  });
});
