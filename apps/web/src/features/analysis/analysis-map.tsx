import { maplibregl } from "../../lib/maplibre";
import { observeMapContainer } from "../../lib/map-lifecycle";
import { classifyAnalysisMapError } from "./analysis-map-errors";
import { useEffect, useRef, useState } from "react";
import type {
  EnvironmentalDatasetSummary,
  RasterAssetSummary,
} from "../../services/api";
import "maplibre-gl/dist/maplibre-gl.css";

const STYLE_URL =
  import.meta.env.VITE_MAP_STYLE_URL ||
  "https://tiles.openfreemap.org/styles/liberty";

export function AnalysisMap({
  asset,
  dataset,
  visible,
  opacity,
}: {
  asset: RasterAssetSummary | null;
  dataset: EnvironmentalDatasetSummary | null;
  visible: boolean;
  opacity: number;
}) {
  const element = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const activeIdRef = useRef<string | null>(null);
  const [ready, setReady] = useState(false);
  const [basemapError, setBasemapError] = useState("");
  const [rasterError, setRasterError] = useState<{
    layerId: string | null;
    message: string;
  } | null>(null);
  const activeId = asset?.id ?? dataset?.id ?? null;
  const template = asset
    ? `/api/v1/rasters/${encodeURIComponent(asset.id)}/tiles/{z}/{x}/{y}`
    : dataset
      ? `/api/v1/environmental-datasets/${encodeURIComponent(dataset.id)}/tiles/{z}/{x}/{y}`
      : null;
  const bbox = asset?.bbox;

  useEffect(() => {
    activeIdRef.current = activeId;
  }, [activeId]);

  useEffect(() => {
    if (!element.current) return;
    setReady(false);
    setBasemapError("");
    setRasterError(null);
    let map: maplibregl.Map;
    try {
      map = new maplibregl.Map({
        container: element.current,
        style: STYLE_URL,
        center: [74.88, 12.87],
        zoom: 8.6,
        attributionControl: {},
        maxZoom: 19,
      });
    } catch {
      queueMicrotask(() =>
        setBasemapError(
          "The map could not initialize in this browser. Check WebGL support.",
        ),
      );
      return;
    }
    mapRef.current = map;
    const stopObserving = observeMapContainer(map, element.current);
    map.addControl(
      new maplibregl.NavigationControl({ visualizePitch: false }),
      "top-right",
    );
    map.addControl(
      new maplibregl.ScaleControl({ maxWidth: 130, unit: "metric" }),
      "bottom-left",
    );
    map.addControl(new maplibregl.FullscreenControl(), "top-right");
    map.once("load", () => setReady(true));
    map.on("error", (event) => {
      const failure = classifyAnalysisMapError(
        event,
        map.isStyleLoaded() === true,
      );
      if (failure?.kind === "raster") {
        setRasterError({
          layerId: activeIdRef.current,
          message: failure.message,
        });
      }
      if (failure?.kind === "basemap") setBasemapError(failure.message);
    });
    return () => {
      stopObserving();
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;
    const source = map.getSource("analysis-raster") as
      | maplibregl.RasterTileSource
      | undefined;
    if (source && template) source.setTiles([template]);
    if (!source && template) {
      map.addSource("analysis-raster", {
        type: "raster",
        tiles: [template],
        tileSize: 256,
        minzoom: 0,
        maxzoom: 22,
      });
      map.addLayer({
        id: "analysis-raster-layer",
        type: "raster",
        source: "analysis-raster",
        paint: { "raster-opacity": opacity, "raster-resampling": "nearest" },
        layout: { visibility: visible ? "visible" : "none" },
      });
    } else if (map.getLayer("analysis-raster-layer")) {
      map.setLayoutProperty(
        "analysis-raster-layer",
        "visibility",
        visible && template ? "visible" : "none",
      );
      map.setPaintProperty("analysis-raster-layer", "raster-opacity", opacity);
    }
    if (bbox && bbox.length === 4) {
      map.fitBounds(
        [
          [bbox[0]!, bbox[1]!],
          [bbox[2]!, bbox[3]!],
        ],
        { padding: 70, maxZoom: 13, duration: 550 },
      );
    }
  }, [activeId, template, visible, opacity, bbox, ready]);

  return (
    <section className="analysis-map" aria-label="Processed raster map">
      <div className="analysis-map__canvas" ref={element} />
      {!ready && !basemapError && (
        <div className="analysis-map__overlay" role="status">
          Loading map and available layer…
        </div>
      )}
      {basemapError && (
        <div
          className="analysis-map__overlay analysis-map__overlay--error"
          role="alert"
        >
          <strong>Map provider unavailable</strong>
          <span>{basemapError}</span>
          <small>
            Check the configured style service and network connection.
          </small>
        </div>
      )}
      {ready && rasterError?.layerId === activeId && (
        <div className="analysis-map__raster-error" role="alert">
          <strong>Raster layer unavailable</strong>
          <span>{rasterError.message}</span>
        </div>
      )}
      {ready && !activeId && (
        <div className="analysis-map__notice" role="status">
          Select a processed raster or imported dataset to view its actual
          pixels.
        </div>
      )}
    </section>
  );
}
