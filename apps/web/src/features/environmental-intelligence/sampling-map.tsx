import { maplibregl } from "../../lib/maplibre";
import {
  getMapFailureMessage,
  observeMapContainer,
} from "../../lib/map-lifecycle";
import { useEffect, useRef, useState } from "react";
import type { SamplingCandidate } from "../../services/api";
import "maplibre-gl/dist/maplibre-gl.css";

const STYLE_URL =
  import.meta.env.VITE_MAP_STYLE_URL ||
  "https://tiles.openfreemap.org/styles/liberty";

export function SamplingMap({
  geometry,
  candidates,
  selectedId,
  onSelect,
}: {
  geometry: Record<string, unknown> | null;
  candidates: SamplingCandidate[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const element = useRef<HTMLDivElement>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const callbacks = useRef({ onSelect });
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    callbacks.current = { onSelect };
  }, [onSelect]);

  useEffect(() => {
    if (!element.current || !geometry) return;
    setReady(false);
    setError("");
    let map: maplibregl.Map;
    try {
      map = new maplibregl.Map({
        container: element.current,
        style: STYLE_URL,
        center: [0, 0],
        zoom: 1,
        attributionControl: { compact: false },
        cooperativeGestures: true,
      });
    } catch {
      queueMicrotask(() =>
        setError(
          "The map could not initialize in this browser. Check WebGL support.",
        ),
      );
      return;
    }
    mapRef.current = map;
    const stopObserving = observeMapContainer(map, element.current);
    map.addControl(
      new maplibregl.NavigationControl({ showCompass: true }),
      "top-right",
    );
    map.addControl(
      new maplibregl.ScaleControl({ unit: "metric" }),
      "bottom-left",
    );
    map.addControl(new maplibregl.FullscreenControl(), "top-right");
    map.on("error", (event) => {
      const failure = getMapFailureMessage(event, map.isStyleLoaded() === true);
      if (failure) setError(failure);
    });
    map.once("load", () => {
      setReady(true);
      map.addSource("sampling-aoi", {
        type: "geojson",
        data: geometry as unknown as GeoJSON.GeoJSON,
      });
      map.addLayer({
        id: "sampling-aoi-fill",
        type: "fill",
        source: "sampling-aoi",
        paint: { "fill-color": "#14A3A5", "fill-opacity": 0.12 },
      });
      map.addLayer({
        id: "sampling-aoi-outline",
        type: "line",
        source: "sampling-aoi",
        paint: { "line-color": "#08304C", "line-width": 2 },
      });
      map.addSource("sampling-candidates", {
        type: "geojson",
        data: { type: "FeatureCollection", features: [] },
      });
      map.addLayer({
        id: "sampling-candidate-points",
        type: "circle",
        source: "sampling-candidates",
        paint: {
          "circle-radius": 6,
          "circle-color": "#d98524",
          "circle-stroke-color": "#ffffff",
          "circle-stroke-width": 2,
        },
      });
      map.on("click", "sampling-candidate-points", (event) => {
        const id = event.features?.[0]?.properties?.id;
        if (typeof id === "string") callbacks.current.onSelect(id);
      });
      map.fitBounds(boundsFor(geometry), {
        padding: 55,
        maxZoom: 13,
        duration: 0,
      });
    });
    return () => {
      stopObserving();
      map.remove();
      mapRef.current = null;
    };
  }, [geometry]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map?.isStyleLoaded() || !map.getSource("sampling-candidates")) return;
    const source = map.getSource(
      "sampling-candidates",
    ) as maplibregl.GeoJSONSource;
    source.setData({
      type: "FeatureCollection",
      features: candidates.map((candidate) => ({
        type: "Feature" as const,
        id: candidate.id,
        geometry: candidate.geometry as GeoJSON.Point,
        properties: {
          id: candidate.id,
          rank: candidate.rank,
          status: candidate.status,
        },
      })),
    });
    if (map.getLayer("sampling-candidate-points")) {
      map.setPaintProperty("sampling-candidate-points", "circle-radius", [
        "case",
        ["==", ["get", "id"], selectedId ?? ""],
        9,
        6,
      ]);
    }
  }, [candidates, selectedId, ready]);

  if (!geometry)
    return (
      <div className="sampling-map-placeholder">
        Map preview appears after a valid, explicitly selected GeoJSON area is
        entered.
      </div>
    );
  return (
    <div
      className="sampling-map"
      ref={element}
      aria-label="Sampling plan AOI and candidate map"
    >
      {!ready && !error && (
        <div className="sampling-map__overlay" role="status">
          Loading map…
        </div>
      )}
      {error && (
        <div className="sampling-map__overlay" role="alert">
          Basemap unavailable: {error}
        </div>
      )}
    </div>
  );
}

function boundsFor(
  input: Record<string, unknown>,
): [[number, number], [number, number]] {
  const coordinates: number[][] = [];
  const visit = (value: unknown): void => {
    if (!Array.isArray(value)) return;
    if (
      value.length >= 2 &&
      typeof value[0] === "number" &&
      typeof value[1] === "number"
    )
      coordinates.push([value[0], value[1]]);
    else value.forEach(visit);
  };
  visit("geometry" in input ? input.geometry : input);
  if (!coordinates.length)
    return [
      [-180, -85],
      [180, 85],
    ];
  const xs = coordinates.map((point) => point[0]!);
  const ys = coordinates.map((point) => point[1]!);
  return [
    [Math.min(...xs), Math.min(...ys)],
    [Math.max(...xs), Math.max(...ys)],
  ];
}
