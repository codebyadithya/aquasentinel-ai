import { getMapFailureMessage } from "../../lib/map-lifecycle";

type AnalysisMapErrorEvent = {
  sourceId?: string;
  error?: { message?: string; name?: string };
};

export function classifyAnalysisMapError(
  event: AnalysisMapErrorEvent,
  styleLoaded: boolean,
): { kind: "basemap" | "raster"; message: string } | null {
  const message = event.error?.message ?? "";
  if (
    event.sourceId === "analysis-raster" ||
    /\/api\/v1\/(?:rasters|environmental-datasets)\//i.test(message)
  ) {
    return {
      kind: "raster",
      message:
        "Authenticated raster tiles could not be loaded. Check the raster tile service and selected dataset, then select the layer again.",
    };
  }

  const basemapFailure = getMapFailureMessage(event, styleLoaded);
  return basemapFailure ? { kind: "basemap", message: basemapFailure } : null;
}
