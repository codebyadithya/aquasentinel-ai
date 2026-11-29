import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { DashboardPage } from "./dashboard-page";

const { dashboard } = vi.hoisted(() => ({ dashboard: vi.fn() }));
vi.mock("../../services/api", () => ({ api: { dashboard } }));

describe("operational overview", () => {
  it("uses persisted counts and reports missing geography without fabricated data", async () => {
    dashboard.mockResolvedValue({
      generated_at_utc: "2026-11-24T00:00:00Z",
      period_start_utc: "2026-11-23T00:00:00Z",
      period_hours: 24,
      reading_count: 0,
      latest_reading_at_utc: null,
      device_counts: {
        registered: 0,
        online: 0,
        stale: 0,
        offline: 0,
        never_connected: 0,
        disabled: 0,
      },
      devices: [],
      recent_readings: [],
      platform_counts: {
        satellite_products: 0,
        active_processing_jobs: 0,
        completed_processing_jobs: 0,
        failed_processing_jobs: 0,
        raster_assets: 0,
        environmental_datasets: 0,
        verified_sampling_sites: 0,
        field_samples: 0,
        groundwater_levels: 0,
        assessment_runs: 0,
        sampling_candidates: 0,
        configured_study_areas: 0,
        verified_study_areas: 0,
      },
      recent_activity: [],
    });
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <DashboardPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(
      await screen.findByText(
        "No verified operational study-area boundary is configured.",
      ),
    ).toBeTruthy();
    expect(screen.getByText(/No sensor readings have arrived/)).toBeTruthy();
    expect(screen.getByText("Processed raster assets")).toBeTruthy();
    expect(
      screen.getByText(
        "No satellite, processing, field, assessment, or sampling-plan events are recorded.",
      ),
    ).toBeTruthy();
  });
});
