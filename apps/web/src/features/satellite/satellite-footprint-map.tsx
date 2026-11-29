import { maplibregl } from "../../lib/maplibre";
import {
  getMapFailureMessage,
  observeMapContainer,
} from "../../lib/map-lifecycle";
import type {
  GeoJSONSource,
  Map as MapLibreMap,
  MapMouseEvent,
} from "maplibre-gl";
import { useEffect, useMemo, useRef, useState } from "react";
import type { SatelliteSearchResult } from "../../services/api";
import {
  buildSatelliteFootprints,
  geometryBounds,
} from "./satellite-footprints";
import "maplibre-gl/dist/maplibre-gl.css";

const styleUrl =
  import.meta.env.VITE_MAP_STYLE_URL ||
  "https://tiles.openfreemap.org/styles/liberty";
const empty: GeoJSON.FeatureCollection = {
  type: "FeatureCollection",
  features: [],
};

export function SatelliteFootprintMap({
  result,
  selectedId,
  onSelect,
  onViewport,
}: {
  result: SatelliteSearchResult | null;
  selectedId: string | null;
  onSelect: (id: string) => void;
  onViewport: (bbox: number[]) => void;
}) {
  const root = useRef<HTMLDivElement>(null);
  const map = useRef<MapLibreMap | null>(null);
  const onSelectRef = useRef(onSelect);
  const onViewportRef = useRef(onViewport);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState(false);
  const footprintData = useMemo(
    () =>
      result
        ? buildSatelliteFootprints(result.products)
        : { collection: empty, validCount: 0, unavailableCount: 0 },
    [result],
  );
  useEffect(() => {
    onSelectRef.current = onSelect;
    onViewportRef.current = onViewport;
  }, [onSelect, onViewport]);

  useEffect(() => {
    if (!root.current) return;
    let instance: MapLibreMap;
    try {
      instance = new maplibregl.Map({
        container: root.current,
        style: styleUrl,
        center: [74.88, 12.87],
        zoom: 8.5,
        attributionControl: { compact: false },
        cooperativeGestures: true,
      });
    } catch {
      queueMicrotask(() => setError(true));
      return;
    }
    map.current = instance;
    const stopObserving = observeMapContainer(instance, root.current);
    instance.addControl(
      new maplibregl.NavigationControl({ showCompass: true }),
      "top-right",
    );
    instance.addControl(
      new maplibregl.ScaleControl({ unit: "metric" }),
      "bottom-left",
    );
    instance.on("load", () => {
      instance.addSource("search-area", { type: "geojson", data: empty });
      instance.addLayer({
        id: "search-area-fill",
        type: "fill",
        source: "search-area",
        paint: { "fill-color": "#14A3A5", "fill-opacity": 0.06 },
      });
      instance.addLayer({
        id: "search-area-line",
        type: "line",
        source: "search-area",
        paint: {
          "line-color": "#14A3A5",
          "line-width": 2,
          "line-dasharray": [3, 2],
        },
      });
      instance.addSource("product-footprints", {
        type: "geojson",
        data: empty,
      });
      instance.addLayer({
        id: "products-s2",
        type: "fill",
        source: "product-footprints",
        filter: ["==", ["get", "mission"], "sentinel-2"],
        paint: { "fill-color": "#14A3A5", "fill-opacity": 0.12 },
      });
      instance.addLayer({
        id: "products-s1",
        type: "fill",
        source: "product-footprints",
        filter: ["==", ["get", "mission"], "sentinel-1"],
        paint: { "fill-color": "#E09A42", "fill-opacity": 0.12 },
      });
      instance.addLayer({
        id: "products-s2-outline",
        type: "line",
        source: "product-footprints",
        filter: ["==", ["get", "mission"], "sentinel-2"],
        paint: {
          "line-color": "#087E80",
          "line-width": 1.5,
          "line-opacity": 0.95,
        },
      });
      instance.addLayer({
        id: "products-s1-outline",
        type: "line",
        source: "product-footprints",
        filter: ["==", ["get", "mission"], "sentinel-1"],
        paint: {
          "line-color": "#B66A14",
          "line-width": 1.5,
          "line-opacity": 0.95,
        },
      });
      instance.addLayer({
        id: "selected-product-fill",
        type: "fill",
        source: "product-footprints",
        filter: ["==", ["get", "product_id"], ""],
        paint: { "fill-color": "#08304C", "fill-opacity": 0.24 },
      });
      instance.addLayer({
        id: "selected-product-line",
        type: "line",
        source: "product-footprints",
        filter: ["==", ["get", "product_id"], ""],
        paint: { "line-color": "#08304C", "line-width": 3 },
      });
      setReady(true);
      const bounds = instance.getBounds();
      onViewportRef.current([
        bounds.getWest(),
        bounds.getSouth(),
        bounds.getEast(),
        bounds.getNorth(),
      ]);
    });
    instance.on("error", (event) => {
      if (getMapFailureMessage(event, instance.isStyleLoaded() === true))
        setError(true);
    });
    instance.on("click", (event: MapMouseEvent) => {
      const feature = instance.queryRenderedFeatures(event.point, {
        layers: [
          "products-s1",
          "products-s2",
          "products-s1-outline",
          "products-s2-outline",
          "selected-product-fill",
          "selected-product-line",
        ],
      })[0];
      const id = feature?.properties?.product_id;
      if (typeof id === "string") onSelectRef.current(id);
    });
    instance.on("moveend", () => {
      const bounds = instance.getBounds();
      onViewportRef.current([
        bounds.getWest(),
        bounds.getSouth(),
        bounds.getEast(),
        bounds.getNorth(),
      ]);
    });
    return () => {
      stopObserving();
      instance.remove();
      map.current = null;
    };
  }, []);

  useEffect(() => {
    const instance = map.current;
    if (!instance || !ready) return;
    (instance.getSource("product-footprints") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: footprintData.collection.features,
    });
    const area: GeoJSON.FeatureCollection = result
      ? {
          type: "FeatureCollection",
          features: [
            {
              type: "Feature",
              geometry: result.search_area_geometry,
              properties: {},
            },
          ],
        }
      : empty;
    (instance.getSource("search-area") as GeoJSONSource).setData(area);
    instance.setFilter("selected-product-line", [
      "==",
      ["get", "product_id"],
      selectedId ?? "",
    ]);
    instance.setFilter("selected-product-fill", [
      "==",
      ["get", "product_id"],
      selectedId ?? "",
    ]);
  }, [footprintData, result, selectedId, ready]);

  function fitResults() {
    const instance = map.current;
    if (!instance) return;
    const bounds = new maplibregl.LngLatBounds();
    let hasBounds = false;
    for (const product of result?.products ?? []) {
      if (!product.geometry) continue;
      const geometryBoundsValue = geometryBounds(product.geometry);
      if (!geometryBoundsValue) continue;
      bounds.extend(geometryBoundsValue[0]);
      bounds.extend(geometryBoundsValue[1]);
      hasBounds = true;
    }
    if (!hasBounds && result?.search_area_geometry) {
      const walk = (coordinates: unknown) => {
        if (
          Array.isArray(coordinates) &&
          coordinates.length >= 2 &&
          typeof coordinates[0] === "number" &&
          typeof coordinates[1] === "number"
        ) {
          bounds.extend([coordinates[0], coordinates[1]]);
          hasBounds = true;
          return;
        }
        if (Array.isArray(coordinates)) coordinates.forEach(walk);
      };
      if (result.search_area_geometry.type !== "GeometryCollection")
        walk(result.search_area_geometry.coordinates);
    }
    if (hasBounds)
      instance.fitBounds(bounds, { padding: 48, maxZoom: 13, duration: 500 });
  }

  return (
    <div
      className="satellite-map-wrap"
      aria-label="Satellite catalogue footprint map"
    >
      <div className="satellite-map-canvas" ref={root} />
      {error && (
        <div className="satellite-map-message" role="alert">
          Basemap is unavailable. Product metadata remains available; check the
          configured provider and network.
        </div>
      )}
      {!ready && !error && (
        <div className="satellite-map-message" role="status">
          Loading basemap…
        </div>
      )}
      {ready &&
        result &&
        result.products.length > 0 &&
        footprintData.validCount === 0 && (
          <div className="satellite-map-notice" role="status">
            Products were found, but the provider supplied no usable product
            footprints. No approximate geometry has been drawn.
          </div>
        )}
      {ready &&
        result &&
        footprintData.validCount > 0 &&
        footprintData.unavailableCount > 0 && (
          <div className="satellite-map-notice" role="status">
            Showing {footprintData.validCount} of {result.products.length}{" "}
            product footprints. {footprintData.unavailableCount} item geometry
            was missing or invalid.
          </div>
        )}
      <button className="satellite-map-fit" type="button" onClick={fitResults}>
        Fit products / search extent
      </button>
      <div className="satellite-map-legend">
        <span>
          <i className="s1" /> Sentinel-1 footprint
        </span>
        <span>
          <i className="s2" /> Sentinel-2 footprint
        </span>
        <span>Dashed outline · search extent</span>
      </div>
    </div>
  );
}
