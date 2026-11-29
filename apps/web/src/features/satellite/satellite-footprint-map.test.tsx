import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type {
  SatelliteProduct,
  SatelliteSearchResult,
} from "../../services/api";
import { SatelliteFootprintMap } from "./satellite-footprint-map";

const mapState = vi.hoisted(() => ({ instances: [] as unknown[] }));

vi.mock("maplibre-gl", () => {
  class FakeMap {
    handlers = new Map<string, (event?: unknown) => void>();
    sources = new Map<string, { setData: ReturnType<typeof vi.fn> }>();
    layers = new Map<string, unknown>();
    setFilter = vi.fn();
    queryRenderedFeatures = vi.fn(() => [
      { properties: { product_id: "s2-product" } },
    ]);
    fitBounds = vi.fn();
    remove = vi.fn();

    constructor() {
      mapState.instances.push(this);
    }
    addControl() {}
    on(name: string, handler: (event?: unknown) => void) {
      this.handlers.set(name, handler);
      if (name === "load") setTimeout(() => handler(), 0);
      return this;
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
    isStyleLoaded() {
      return true;
    }
    getBounds() {
      return {
        getWest: () => 74,
        getSouth: () => 12,
        getEast: () => 76,
        getNorth: () => 14,
      };
    }
    resize() {}
  }
  class Control {}
  class Bounds {
    points: number[][] = [];
    extend(point: number[]) {
      this.points.push(point);
      return this;
    }
  }
  return {
    setWorkerUrl: vi.fn(),
    Map: FakeMap,
    NavigationControl: Control,
    ScaleControl: Control,
    LngLatBounds: Bounds,
  };
});

afterEach(() => {
  cleanup();
  mapState.instances.length = 0;
});

const polygon: GeoJSON.Polygon = {
  type: "Polygon",
  coordinates: [
    [
      [74, 12],
      [75, 12],
      [75, 13],
      [74, 13],
      [74, 12],
    ],
  ],
};

const product: SatelliteProduct = {
  id: "s2-product",
  provider: "cdse-stac",
  external_item_id: "S2B_MSIL2A_TEST",
  collection_id: "sentinel-2-l2a",
  title: "Sentinel-2 test fixture",
  acquired_at: "2026-11-21T05:21:19Z",
  geometry: polygon,
  geometry_status: "valid",
  bbox: [74, 12, 75, 13],
  platform: "sentinel-2b",
  product_type: "S2MSI2A",
  cloud_cover: 1.44,
  item_url: null,
  normalized_metadata: {},
  source_metadata: {},
  first_discovered_at: "2026-11-25T00:00:00Z",
  last_refreshed_at: "2026-11-25T00:00:00Z",
};

function searchResult(): SatelliteSearchResult {
  return {
    search_id: "search-1",
    products: [product],
    result_count: 1,
    discovered_count: 1,
    geometry_count: 1,
    downloaded_count: 0,
    page: 1,
    next_page_available: false,
    provider_version: "1.1.0",
    searched_at: "2026-11-25T00:00:00Z",
    search_area_source: "viewport",
    search_area_status: "temporary_viewport",
    search_area_geometry: polygon,
  };
}

describe("SatelliteFootprintMap", () => {
  it("renders actual footprint features, highlights selection, and cleans up", async () => {
    const onSelect = vi.fn();
    const view = render(
      <SatelliteFootprintMap
        result={searchResult()}
        selectedId="s2-product"
        onSelect={onSelect}
        onViewport={vi.fn()}
      />,
    );
    await waitFor(() => expect(mapState.instances).toHaveLength(1));
    const map = mapState.instances[0] as {
      sources: Map<string, { setData: ReturnType<typeof vi.fn> }>;
      layers: Map<string, unknown>;
      setFilter: ReturnType<typeof vi.fn>;
      handlers: Map<string, (event?: unknown) => void>;
      queryRenderedFeatures: ReturnType<typeof vi.fn>;
      fitBounds: ReturnType<typeof vi.fn>;
      remove: ReturnType<typeof vi.fn>;
    };
    await waitFor(() =>
      expect(map.sources.get("product-footprints")?.setData).toHaveBeenCalled(),
    );
    const geojson = map.sources
      .get("product-footprints")
      ?.setData.mock.calls.at(-1)?.[0] as GeoJSON.FeatureCollection;
    expect(geojson.features).toHaveLength(1);
    expect(geojson.features[0]?.geometry).toEqual(polygon);
    expect(geojson.features[0]?.properties).toMatchObject({
      product_id: "s2-product",
      collection_id: "sentinel-2-l2a",
      mission: "sentinel-2",
    });
    expect(map.layers.has("products-s1-outline")).toBe(true);
    expect(map.layers.has("products-s2-outline")).toBe(true);
    expect(map.setFilter).toHaveBeenCalledWith("selected-product-line", [
      "==",
      ["get", "product_id"],
      "s2-product",
    ]);

    map.handlers.get("click")?.({ point: {} });
    expect(map.queryRenderedFeatures).toHaveBeenCalled();
    expect(onSelect).toHaveBeenCalledWith("s2-product");
    fireEvent.click(
      screen.getByRole("button", { name: "Fit products / search extent" }),
    );
    expect(map.fitBounds).toHaveBeenCalled();

    view.unmount();
    expect(map.remove).toHaveBeenCalledOnce();
  });

  it("explains when results have no usable footprint geometry", async () => {
    render(
      <SatelliteFootprintMap
        result={{
          ...searchResult(),
          products: [
            { ...product, geometry: null, geometry_status: "missing" },
          ],
          geometry_count: 0,
        }}
        selectedId={null}
        onSelect={vi.fn()}
        onViewport={vi.fn()}
      />,
    );
    expect(
      await screen.findByText(/no usable product footprints/i),
    ).toBeTruthy();
  });
});
