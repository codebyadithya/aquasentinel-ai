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
import { GeospatialMapPage } from "./geospatial-map-page";
import { api } from "../../services/api";

vi.mock("./map-canvas", () => ({
  MapCanvas: (props: {
    stations?: {
      features: Array<{ id: string; properties: { name: string } }>;
    };
    studyAreas: Array<{ name: string; is_active: boolean }>;
    showUnverified: boolean;
    onViewportChange: (bbox: string) => void;
    onSelectStation: (id: string) => void;
  }) => (
    <div aria-label="Interactive geospatial map">
      <button
        type="button"
        onClick={() => props.onViewportChange("74.7,12.7,75,13")}
      >
        Load map extent
      </button>
      <button
        type="button"
        onClick={() => {
          const feature = props.stations?.features[0];
          if (feature) props.onSelectStation(feature.id);
        }}
      >
        Select first map station
      </button>
      <span data-testid="unverified-layer-state">
        {String(props.showUnverified)}
      </span>
      <span data-testid="boundary-state">
        {props.studyAreas.find((area) => area.is_active)?.name ?? "none"}
      </span>
    </div>
  ),
}));

const adminUser = {
  id: "admin-1",
  email: "admin@example.test",
  full_name: "Map Administrator",
  role: "admin" as const,
  is_active: true,
  must_change_password: false,
  last_login_at: null,
};

afterEach(() => cleanup());

function renderPage() {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <AuthProvider>
          <GeospatialMapPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("geospatial map workspace", () => {
  it("shows an honest empty state when there is no boundary or station", async () => {
    vi.spyOn(api, "me").mockResolvedValue(adminUser);
    vi.spyOn(api, "stations").mockResolvedValue([]);
    vi.spyOn(api, "studyAreas").mockResolvedValue([]);
    vi.spyOn(api, "stationsGeoJson").mockResolvedValue({
      type: "FeatureCollection",
      features: [],
      limit: 1000,
      offset: 0,
    });
    renderPage();
    expect(
      await screen.findByText("Study-area boundary not configured"),
    ).toBeTruthy();
    expect(
      await screen.findByText("No monitoring stations are registered."),
    ).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Load map extent" }));
    expect(
      await screen.findByText(/No verified, located stations intersect/),
    ).toBeTruthy();
  });

  it("loads map features for the viewport and synchronizes station selection", async () => {
    vi.spyOn(api, "me").mockResolvedValue(adminUser);
    vi.spyOn(api, "stations").mockResolvedValue([
      {
        id: "station-1",
        station_code: "TEST-01",
        name: "Test station",
        coordinate_verification_status: "verified",
        longitude: 74.85,
        latitude: 12.85,
        device_ids: [],
      },
    ]);
    vi.spyOn(api, "studyAreas").mockResolvedValue([]);
    vi.spyOn(api, "stationsGeoJson").mockResolvedValue({
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          id: "station-1",
          geometry: { type: "Point", coordinates: [74.85, 12.85] },
          properties: {
            station_id: "station-1",
            station_code: "TEST-01",
            name: "Test station",
            coordinate_verification_status: "verified",
            coordinate_source: "Test fixture",
            device_count: 0,
            device_status: "no_devices",
            devices: [],
            latest_observation_at_utc: null,
            latest_tds_probe_voltage_mv: null,
            latest_water_temp_c: null,
            latest_temperature_valid: null,
            latest_sample_source: null,
          },
        },
      ],
      limit: 1000,
      offset: 0,
    });
    renderPage();
    fireEvent.click(
      await screen.findByRole("button", { name: "Load map extent" }),
    );
    await waitFor(() => expect(api.stationsGeoJson).toHaveBeenCalled());
    fireEvent.click(
      screen.getByRole("button", { name: "Select first map station" }),
    );
    expect((await screen.findAllByText("Test station")).length).toBeGreaterThan(
      0,
    );
    expect(screen.getByText("74.85000, 12.85000")).toBeTruthy();
  });

  it("renders only configured active study-area data", async () => {
    vi.spyOn(api, "me").mockResolvedValue(adminUser);
    vi.spyOn(api, "stations").mockResolvedValue([]);
    vi.spyOn(api, "stationsGeoJson").mockResolvedValue({
      type: "FeatureCollection",
      features: [],
      limit: 1000,
      offset: 0,
    });
    vi.spyOn(api, "studyAreas").mockResolvedValue([
      {
        id: "area-1",
        name: "Sourced provisional area",
        slug: "sourced-area",
        description: null,
        geometry: { type: "MultiPolygon", coordinates: [] },
        boundary_type: "operational_study_area",
        source_name: "Test dataset",
        source_publisher: "Test publisher",
        source_url: null,
        source_accessed_at: null,
        licence: "Test-only terms",
        processing_method: "Test fixture",
        verification_status: "provisional",
        verification_method: null,
        verification_notes: null,
        is_active: true,
        verified_at: null,
        created_at: "2026-11-23T00:00:00Z",
        updated_at: "2026-11-23T00:00:00Z",
      },
    ]);
    renderPage();
    expect(
      await screen.findByText(/Sourced provisional area · Test publisher/),
    ).toBeTruthy();
    expect(screen.getByTestId("boundary-state").textContent).toBe(
      "Sourced provisional area",
    );
  });
});
