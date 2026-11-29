import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { AuthProvider } from "../auth/auth";
import {
  api,
  type SatelliteProduct,
  type SatelliteSearchResult,
} from "../../services/api";
import { SatelliteDataPage } from "./satellite-data-page";

vi.mock("./satellite-footprint-map", () => ({
  SatelliteFootprintMap: (props: {
    result: SatelliteSearchResult | null;
    selectedId: string | null;
    onSelect: (id: string) => void;
    onViewport: (bbox: number[]) => void;
  }) => (
    <div aria-label="Catalogue footprint map">
      <button
        type="button"
        onClick={() => props.onViewport([74.7, 12.7, 75, 13])}
      >
        Capture viewport
      </button>
      <span>{props.result?.products.length ?? 0} mapped products</span>
      <span>{props.selectedId ?? "no selection"}</span>
      {props.result?.products.map((product) => (
        <button key={product.id} onClick={() => props.onSelect(product.id)}>
          {product.external_item_id}
        </button>
      ))}
    </div>
  ),
}));

const user = {
  id: "user-1",
  email: "viewer@example.test",
  full_name: "Satellite Viewer",
  role: "viewer" as const,
  is_active: true,
  must_change_password: false,
  last_login_at: null,
};
const geometry: GeoJSON.Geometry = {
  type: "Polygon",
  coordinates: [
    [
      [74.7, 12.7],
      [75, 12.7],
      [75, 13],
      [74.7, 13],
      [74.7, 12.7],
    ],
  ],
};
const product: SatelliteProduct = {
  id: "catalog-1",
  provider: "cdse-stac",
  external_item_id: "S2A_LIVE_FIXTURE",
  collection_id: "sentinel-2-l2a",
  title: "Test item only",
  acquired_at: "2026-11-01T05:00:00Z",
  geometry,
  geometry_status: "valid",
  bbox: [74.7, 12.7, 75, 13],
  platform: "sentinel-2a",
  product_type: "S2MSI2A",
  cloud_cover: 12,
  item_url: "https://stac.dataspace.copernicus.eu/v1/items/example",
  normalized_metadata: { processing_level: "L2A" },
  source_metadata: {},
  first_discovered_at: "2026-11-23T00:00:00Z",
  last_refreshed_at: "2026-11-23T00:00:00Z",
};

afterEach(() => cleanup());

function renderPage() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <AuthProvider>
          <SatelliteDataPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("satellite data explorer", () => {
  it("uses live collection metadata and renders an empty response without sample rows", async () => {
    vi.spyOn(api, "me").mockResolvedValue(user);
    vi.spyOn(api, "satelliteStatus").mockResolvedValue({
      available: true,
      provider: "CDSE",
      endpoint: "https://stac.dataspace.copernicus.eu/v1/",
      stac_version: "1.0.0",
    });
    vi.spyOn(api, "satelliteCollections").mockResolvedValue([
      {
        id: "sentinel-2-l2a",
        title: "Sentinel-2 Level-2A",
        queryables: { "eo:cloud_cover": { type: "number" } },
      },
    ]);
    vi.spyOn(api, "satelliteCollection").mockResolvedValue({
      id: "sentinel-2-l2a",
      queryables: { "eo:cloud_cover": { type: "number" } },
    });
    vi.spyOn(api, "studyAreas").mockResolvedValue([]);
    vi.spyOn(api, "satelliteSearchHistory").mockResolvedValue([]);
    vi.spyOn(api, "satelliteSearch").mockResolvedValue({
      search_id: "search-1",
      products: [],
      result_count: 0,
      discovered_count: 0,
      geometry_count: 0,
      downloaded_count: 0,
      page: 1,
      next_page_available: false,
      provider_version: "1.1.0",
      searched_at: "2026-11-23T00:00:00Z",
      search_area_source: "viewport",
      search_area_status: "temporary_viewport",
      search_area_geometry: geometry,
    });
    renderPage();
    expect(await screen.findByText("Sentinel-2 Level-2A")).toBeTruthy();
    fireEvent.click(screen.getByText("Capture viewport"));
    fireEvent.click(screen.getByRole("button", { name: "Search products" }));
    expect(
      await screen.findByText("No products match this search"),
    ).toBeTruthy();
    expect(screen.queryByText("S2A_LIVE_FIXTURE")).toBeNull();
  });

  it("shows returned product metadata and synchronizes map selection", async () => {
    vi.spyOn(api, "me").mockResolvedValue(user);
    vi.spyOn(api, "satelliteStatus").mockResolvedValue({
      available: true,
      provider: "CDSE",
      endpoint: "https://stac.dataspace.copernicus.eu/v1/",
    });
    vi.spyOn(api, "satelliteCollections").mockResolvedValue([
      {
        id: "sentinel-2-l2a",
        title: "Sentinel-2 Level-2A",
        queryables: { "eo:cloud_cover": { type: "number" } },
      },
    ]);
    vi.spyOn(api, "satelliteCollection").mockResolvedValue({
      id: "sentinel-2-l2a",
      queryables: { "eo:cloud_cover": { type: "number" } },
    });
    vi.spyOn(api, "studyAreas").mockResolvedValue([]);
    vi.spyOn(api, "satelliteSearchHistory").mockResolvedValue([]);
    vi.spyOn(api, "satelliteSearch").mockResolvedValue({
      search_id: "search-2",
      products: [product],
      result_count: 1,
      discovered_count: 1,
      geometry_count: 1,
      downloaded_count: 0,
      page: 1,
      next_page_available: false,
      provider_version: "1.1.0",
      searched_at: "2026-11-23T00:00:00Z",
      search_area_source: "viewport",
      search_area_status: "temporary_viewport",
      search_area_geometry: geometry,
    });
    renderPage();
    await screen.findByText("Sentinel-2 Level-2A");
    fireEvent.click(screen.getByText("Capture viewport"));
    fireEvent.click(screen.getByRole("button", { name: "Search products" }));
    expect(await screen.findByText("S2A_LIVE_FIXTURE")).toBeTruthy();
    expect(screen.getByText("12% cloud cover")).toBeTruthy();
    await waitFor(() => expect(screen.getByText("catalog-1")).toBeTruthy());
  });

  it("labels discovered, spatial, and downloaded counts separately", async () => {
    vi.spyOn(api, "me").mockResolvedValue(user);
    vi.spyOn(api, "satelliteStatus").mockResolvedValue({
      available: true,
      provider: "CDSE",
      endpoint: "https://stac.dataspace.copernicus.eu/v1/",
    });
    vi.spyOn(api, "satelliteCollections").mockResolvedValue([
      { id: "sentinel-2-l2a", title: "Sentinel-2 Level-2A" },
    ]);
    vi.spyOn(api, "satelliteCollection").mockResolvedValue({
      id: "sentinel-2-l2a",
      queryables: { "eo:cloud_cover": { type: "number" } },
    });
    vi.spyOn(api, "studyAreas").mockResolvedValue([]);
    vi.spyOn(api, "satelliteSearchHistory").mockResolvedValue([
      {
        search_id: "search-3",
        collection_ids: ["sentinel-2-l2a"],
        area_source: "viewport",
        area_snapshot: {},
        datetime: "2026-10-26T00:00:00Z/2026-11-25T00:00:00Z",
        filters: {},
        result_count: 8,
        discovered_count: 8,
        geometry_count: 8,
        downloaded_count: 0,
        status: "succeeded",
        searched_at: "2026-11-25T00:00:00Z",
        next_page_available: false,
      },
    ]);
    vi.spyOn(api, "satelliteSearch").mockResolvedValue({
      search_id: "search-3",
      products: Array.from({ length: 8 }, (_, index) => ({
        ...product,
        id: `catalog-${index}`,
        external_item_id: `S2_TEST_${index}`,
      })),
      result_count: 8,
      discovered_count: 8,
      geometry_count: 8,
      downloaded_count: 0,
      page: 1,
      next_page_available: false,
      provider_version: "1.1.0",
      searched_at: "2026-11-25T00:00:00Z",
      search_area_source: "viewport",
      search_area_status: "temporary_viewport",
      search_area_geometry: geometry,
    });
    renderPage();
    await screen.findByText("Sentinel-2 Level-2A");
    fireEvent.click(screen.getByText("Capture viewport"));
    fireEvent.click(screen.getByRole("button", { name: "Search products" }));

    expect(await screen.findByText("8 footprints · 8 discovered")).toBeTruthy();
    expect(
      await screen.findByText(/8 discovered · 8 footprints · 0 downloaded/),
    ).toBeTruthy();
  });
});
