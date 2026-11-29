import { cleanup, render, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MapCanvas } from "./map-canvas";
import type { StationFeatureCollection } from "../../services/api";

const mapState = vi.hoisted(() => ({
  instances: [] as unknown[],
  options: [] as unknown[],
  workerUrls: [] as string[],
}));

vi.mock("maplibre-gl", () => {
  class FakeMap {
    handlers = new Map<string, (event?: unknown) => void>();
    sources = new Map<string, { setData: ReturnType<typeof vi.fn> }>();
    layers = new Map<string, unknown>();
    canvas = { style: { cursor: "" } };
    removed = false;

    constructor(options: unknown) {
      mapState.instances.push(this);
      mapState.options.push(options);
    }
    addControl() {}
    on(name: string, handler: (event?: unknown) => void) {
      this.handlers.set(name, handler);
      if (name === "load") setTimeout(() => handler(), 0);
      return this;
    }
    off(name: string) {
      this.handlers.delete(name);
    }
    addSource(id: string) {
      this.sources.set(id, { setData: vi.fn() });
    }
    getSource(id: string) {
      return this.sources.get(id);
    }
    addLayer(layer: { id: string }) {
      this.layers.set(layer.id, layer);
    }
    getLayer(id: string) {
      return this.layers.get(id);
    }
    setLayoutProperty() {}
    setPaintProperty() {}
    getBounds() {
      return {
        getWest: () => 74.7,
        getSouth: () => 12.7,
        getEast: () => 75.1,
        getNorth: () => 13.1,
      };
    }
    queryRenderedFeatures() {
      return [];
    }
    getCanvas() {
      return this.canvas;
    }
    isStyleLoaded() {
      return true;
    }
    remove() {
      this.removed = true;
    }
    fitBounds() {}
  }
  class Control {}
  class Bounds {
    extend() {
      return this;
    }
  }
  return {
    setWorkerUrl: (url: string) => mapState.workerUrls.push(url),
    Map: FakeMap,
    NavigationControl: Control,
    ScaleControl: Control,
    FullscreenControl: Control,
    LngLatBounds: Bounds,
  };
});

afterEach(() => {
  cleanup();
  mapState.instances.length = 0;
  mapState.options.length = 0;
});

const emptyStations: StationFeatureCollection = {
  type: "FeatureCollection",
  features: [],
  limit: 500,
  offset: 0,
};

describe("MapLibre canvas lifecycle", () => {
  it("registers Vite's emitted worker URL once before map creation", () => {
    expect(mapState.workerUrls).toHaveLength(1);
    expect(mapState.workerUrls[0]).toMatch(/maplibre-gl-worker/);
    expect(new URL(mapState.workerUrls[0]!).origin).toBe(
      window.location.origin,
    );
  });

  it("initializes the configured map, adds data sources, and removes it on unmount", async () => {
    const view = render(
      <MapCanvas
        stations={emptyStations}
        studyAreas={[]}
        showUnverified={false}
        showBoundary
        placementMode={false}
        selectedStationId={null}
        onSelectStation={() => {}}
        onChooseCoordinate={() => {}}
        onViewportChange={() => {}}
      />,
    );
    await waitFor(() => expect(mapState.instances).toHaveLength(1));
    const map = mapState.instances[0] as {
      sources: Map<string, { setData: ReturnType<typeof vi.fn> }>;
      removed: boolean;
      handlers: Map<string, (event?: unknown) => void>;
    };
    expect(map.sources.has("monitoring-stations")).toBe(true);
    expect(map.sources.has("study-area-boundaries")).toBe(true);
    expect(mapState.options).toHaveLength(1);
    map.handlers.get("error")?.({
      error: { name: "ErrorEvent", message: "Worker failed to load" },
    });
    expect((await view.findByRole("alert")).textContent).toContain(
      "map could not finish starting",
    );
    view.unmount();
    expect(map.removed).toBe(true);
  });
});
