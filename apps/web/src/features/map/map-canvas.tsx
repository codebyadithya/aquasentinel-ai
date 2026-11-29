import { maplibregl } from "../../lib/maplibre";
import {
  getMapFailureMessage,
  observeMapContainer,
} from "../../lib/map-lifecycle";
import {
  type GeoJSONSource,
  type Map as MapLibreMap,
  type MapMouseEvent,
} from "maplibre-gl";
import { useEffect, useRef, useState } from "react";
import type { StationFeatureCollection, StudyArea } from "../../services/api";

import "maplibre-gl/dist/maplibre-gl.css";

const EMPTY_FEATURES: GeoJSON.FeatureCollection = {
  type: "FeatureCollection",
  features: [],
};
const INITIAL_VIEW: [number, number] = [74.88, 12.87];
const STYLE_URL =
  import.meta.env.VITE_MAP_STYLE_URL ||
  "https://tiles.openfreemap.org/styles/liberty";

function areaCollection(areas: StudyArea[]) {
  return {
    type: "FeatureCollection" as const,
    features: areas.map((area) => ({
      type: "Feature" as const,
      id: area.id,
      geometry: area.geometry,
      properties: {
        area_id: area.id,
        name: area.name,
        verification_status: area.verification_status,
        is_active: area.is_active,
      },
    })),
  };
}

export function MapCanvas({
  stations,
  studyAreas,
  showUnverified,
  showBoundary,
  placementMode,
  selectedStationId,
  onSelectStation,
  onChooseCoordinate,
  onViewportChange,
}: {
  stations: StationFeatureCollection | undefined;
  studyAreas: StudyArea[];
  showUnverified: boolean;
  showBoundary: boolean;
  placementMode: boolean;
  selectedStationId: string | null;
  onSelectStation: (id: string) => void;
  onChooseCoordinate: (longitude: number, latitude: number) => void;
  onViewportChange: (bbox: string) => void;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const callbacksRef = useRef({
    onSelectStation,
    onChooseCoordinate,
    onViewportChange,
  });
  const [mapReady, setMapReady] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);
  const [mapKey, setMapKey] = useState(0);
  useEffect(() => {
    callbacksRef.current = {
      onSelectStation,
      onChooseCoordinate,
      onViewportChange,
    };
  }, [onSelectStation, onChooseCoordinate, onViewportChange]);

  useEffect(() => {
    if (!containerRef.current) return;
    setMapReady(false);
    setMapError(null);
    let map: MapLibreMap;
    try {
      map = new maplibregl.Map({
        container: containerRef.current,
        style: STYLE_URL,
        center: INITIAL_VIEW,
        zoom: 10.4,
        attributionControl: { compact: false },
        cooperativeGestures: true,
      });
    } catch {
      queueMicrotask(() =>
        setMapError(
          "The map could not initialize in this browser. Check WebGL support and retry.",
        ),
      );
      return;
    }
    mapRef.current = map;
    const stopObserving = observeMapContainer(map, containerRef.current);
    map.addControl(
      new maplibregl.NavigationControl({ showCompass: true }),
      "top-right",
    );
    map.addControl(
      new maplibregl.ScaleControl({ unit: "metric" }),
      "bottom-left",
    );
    map.addControl(new maplibregl.FullscreenControl(), "top-right");

    const reportViewport = () => {
      const bounds = map.getBounds();
      callbacksRef.current.onViewportChange(
        [
          bounds.getWest(),
          bounds.getSouth(),
          bounds.getEast(),
          bounds.getNorth(),
        ].join(","),
      );
    };
    const addSourcesAndLayers = () => {
      if (!map.getSource("monitoring-stations")) {
        map.addSource("monitoring-stations", {
          type: "geojson",
          data: EMPTY_FEATURES,
        });
        map.addLayer({
          id: "station-unverified",
          type: "circle",
          source: "monitoring-stations",
          filter: [
            "==",
            ["get", "coordinate_verification_status"],
            "unverified",
          ],
          layout: { visibility: "none" },
          paint: {
            "circle-radius": 8,
            "circle-color": "#d98524",
            "circle-stroke-width": 2,
            "circle-stroke-color": "#ffffff",
          },
        });
        map.addLayer({
          id: "station-verified",
          type: "circle",
          source: "monitoring-stations",
          filter: ["==", ["get", "coordinate_verification_status"], "verified"],
          paint: {
            "circle-radius": [
              "case",
              ["==", ["get", "station_id"], selectedStationId ?? ""],
              10,
              7,
            ],
            "circle-color": "#138f93",
            "circle-stroke-width": 2,
            "circle-stroke-color": "#ffffff",
          },
        });
      }
      if (!map.getSource("study-area-boundaries")) {
        map.addSource("study-area-boundaries", {
          type: "geojson",
          data: EMPTY_FEATURES,
        });
        map.addLayer({
          id: "study-area-fill",
          type: "fill",
          source: "study-area-boundaries",
          filter: ["==", ["get", "is_active"], true],
          layout: { visibility: showBoundary ? "visible" : "none" },
          paint: {
            "fill-color": [
              "case",
              ["==", ["get", "verification_status"], "verified"],
              "#138f93",
              "#d98524",
            ],
            "fill-opacity": 0.12,
          },
        });
        map.addLayer({
          id: "study-area-line",
          type: "line",
          source: "study-area-boundaries",
          filter: ["==", ["get", "is_active"], true],
          layout: { visibility: showBoundary ? "visible" : "none" },
          paint: {
            "line-color": [
              "case",
              ["==", ["get", "verification_status"], "verified"],
              "#138f93",
              "#d98524",
            ],
            "line-width": 2,
            "line-dasharray": [2, 1],
          },
        });
      }
      setMapReady(true);
      reportViewport();
    };

    map.on("load", addSourcesAndLayers);
    map.on("error", (event) => {
      const failure = getMapFailureMessage(event, map.isStyleLoaded() === true);
      if (failure) setMapError(failure);
    });
    map.on("click", (event: MapMouseEvent) => {
      const features = map.queryRenderedFeatures(event.point, {
        layers: ["station-verified", "station-unverified"],
      });
      const stationId = features[0]?.properties?.station_id;
      if (typeof stationId === "string")
        callbacksRef.current.onSelectStation(stationId);
    });
    map.on("moveend", reportViewport);
    return () => {
      stopObserving();
      map.remove();
      mapRef.current = null;
    };
    // A new map instance is only required if its style provider changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapKey]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    const stationSource = map.getSource("monitoring-stations") as
      | GeoJSONSource
      | undefined;
    stationSource?.setData(
      (stations ?? EMPTY_FEATURES) as GeoJSON.FeatureCollection,
    );
    const boundarySource = map.getSource("study-area-boundaries") as
      | GeoJSONSource
      | undefined;
    boundarySource?.setData(
      areaCollection(studyAreas) as GeoJSON.FeatureCollection,
    );
  }, [stations, studyAreas, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;
    if (map.getLayer("station-unverified")) {
      map.setLayoutProperty(
        "station-unverified",
        "visibility",
        showUnverified ? "visible" : "none",
      );
    }
    for (const layer of ["study-area-fill", "study-area-line"]) {
      if (map.getLayer(layer))
        map.setLayoutProperty(
          layer,
          "visibility",
          showBoundary ? "visible" : "none",
        );
    }
    if (map.getLayer("station-verified")) {
      map.setPaintProperty("station-verified", "circle-radius", [
        "case",
        ["==", ["get", "station_id"], selectedStationId ?? ""],
        10,
        7,
      ]);
    }
  }, [showUnverified, showBoundary, selectedStationId, mapReady]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !placementMode) return;
    map.getCanvas().style.cursor = "crosshair";
    const choose = (event: MapMouseEvent) =>
      callbacksRef.current.onChooseCoordinate(
        event.lngLat.lng,
        event.lngLat.lat,
      );
    map.on("click", choose);
    return () => {
      map.off("click", choose);
      map.getCanvas().style.cursor = "";
    };
  }, [placementMode]);

  function fitToData() {
    const map = mapRef.current;
    if (!map) return;
    const points = stations?.features ?? [];
    if (points.length) {
      const bounds = new maplibregl.LngLatBounds();
      points.forEach((feature) => bounds.extend(feature.geometry.coordinates));
      map.fitBounds(bounds, { padding: 70, maxZoom: 13, duration: 650 });
      return;
    }
    const active = studyAreas.find((area) => area.is_active);
    if (!active) return;
    const bounds = new maplibregl.LngLatBounds();
    active.geometry.coordinates.flat(2).forEach((position) => {
      bounds.extend(position as [number, number]);
    });
    map.fitBounds(bounds, { padding: 60, maxZoom: 13, duration: 650 });
  }

  return (
    <section
      className="map-canvas-wrap"
      aria-label="Interactive geospatial map"
    >
      <div ref={containerRef} className="map-canvas" />
      {!mapReady && !mapError && (
        <div className="map-overlay map-overlay--loading" role="status">
          Loading basemap…
        </div>
      )}
      {mapError && (
        <div className="map-overlay map-overlay--error" role="alert">
          <strong>Basemap unavailable</strong>
          <span>{mapError}</span>
          <button type="button" onClick={() => setMapKey((key) => key + 1)}>
            Retry map
          </button>
        </div>
      )}
      {placementMode && (
        <div className="map-placement-hint" role="status">
          Click the map to set this station’s unverified coordinate
        </div>
      )}
      <button className="map-fit-button" onClick={fitToData} type="button">
        Fit available data
      </button>
    </section>
  );
}
