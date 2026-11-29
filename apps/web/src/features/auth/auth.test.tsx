import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AuthProvider, LoginPage, ProtectedRoute } from "./auth";
import { api } from "../../services/api";
import { MonitorPage } from "../monitor/monitor-page";
import { OneTimeToken } from "../devices/devices-page";
import { Dialog } from "../../components/ui/dialog";
import type { ReactNode } from "react";
import { AppLayout } from "../app/app-layout";

function renderApp(path: string, routes: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <Routes>{routes}</Routes>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("application authentication routes", () => {
  it("redirects an unauthenticated visitor to login", async () => {
    vi.spyOn(api, "me").mockResolvedValue(null as never);
    renderApp(
      "/app",
      <>
        <Route element={<ProtectedRoute />}>
          <Route element={<p>Protected overview</p>} path="/app" />
        </Route>
        <Route element={<p>Sign in to AquaSentinel</p>} path="/login" />
      </>,
    );
    expect(await screen.findByText("Sign in to AquaSentinel")).toBeTruthy();
    expect(screen.queryByText("Protected overview")).toBeNull();
  });

  it("submits login and navigates into the application", async () => {
    vi.spyOn(api, "me").mockResolvedValue(null as never);
    vi.spyOn(api, "login").mockResolvedValue({
      user: {
        id: "user-1",
        email: "operator@example.test",
        full_name: "Field Operator",
        role: "operator",
        is_active: true,
        must_change_password: false,
        last_login_at: null,
      },
      must_change_password: false,
    });
    renderApp(
      "/login",
      <>
        <Route element={<LoginPage />} path="/login" />
        <Route element={<p>Overview loaded</p>} path="/app" />
      </>,
    );
    fireEvent.change(await screen.findByLabelText("Email address"), {
      target: { value: "operator@example.test" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "valid-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Overview loaded")).toBeTruthy();
  });

  it("blocks the administrator route for a viewer", async () => {
    vi.spyOn(api, "me").mockResolvedValue({
      id: "user-2",
      email: "viewer@example.test",
      full_name: "Read Only",
      role: "viewer",
      is_active: true,
      must_change_password: false,
      last_login_at: null,
    });
    renderApp(
      "/app/users",
      <>
        <Route element={<ProtectedRoute />}>
          <Route element={<p>Overview</p>} path="/app" />
          <Route element={<ProtectedRoute adminOnly />}>
            <Route element={<p>User administration</p>} path="/app/users" />
          </Route>
        </Route>
      </>,
    );
    await waitFor(() => expect(screen.getByText("Overview")).toBeTruthy());
    expect(screen.queryByText("User administration")).toBeNull();
  });

  it("shows the user-management navigation to an administrator and logs out", async () => {
    vi.spyOn(api, "me").mockResolvedValue({
      id: "user-3",
      email: "admin@example.test",
      full_name: "Workspace Admin",
      role: "admin",
      is_active: true,
      must_change_password: false,
      last_login_at: null,
    });
    vi.spyOn(api, "dashboard").mockResolvedValue({
      generated_at_utc: new Date().toISOString(),
      period_start_utc: new Date().toISOString(),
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
    vi.spyOn(api, "logout").mockResolvedValue(undefined);
    renderApp(
      "/app",
      <>
        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />} path="/app">
            <Route element={<p>Overview body</p>} index />
          </Route>
        </Route>
        <Route element={<p>Login route</p>} path="/login" />
      </>,
    );
    expect(
      await screen.findByRole("link", { name: "User management" }),
    ).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByText("Login route")).toBeTruthy();
  });

  it("shows an unavailable state instead of substituting data when the API fails", async () => {
    vi.spyOn(api, "me").mockRejectedValue(new Error("connection refused"));
    renderApp("/login", <Route element={<LoginPage />} path="/login" />);
    expect(
      await screen.findByText("Application service unavailable"),
    ).toBeTruthy();
  });

  it("shows a real empty telemetry state when the registry has no devices", async () => {
    vi.spyOn(api, "devices").mockResolvedValue([]);
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={queryClient}>
        <MonitorPage />
      </QueryClientProvider>,
    );
    expect(await screen.findByText("No devices are registered")).toBeTruthy();
    expect(screen.queryByText(/mV/)).toBeNull();
  });

  it("shows the provisioning token with a one-time warning and no retrieval claim", async () => {
    const device = {
      id: "dev-1",
      device_id: "AQUASENTINEL_TEST",
      device_name: null,
      hardware_model: null,
      firmware_version: null,
      sample_source: "demo_sample",
      status: "active",
      station_id: null,
      first_seen_at: null,
      last_seen_at: null,
      last_ip: null,
      device_token: "as1_one_time_test_secret",
    };
    render(
      <Dialog
        description="Store securely."
        title="One-time token"
        trigger={<button type="button">Open token</button>}
      >
        <OneTimeToken device={device} onDismiss={() => undefined} />
      </Dialog>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Open token" }));
    expect(await screen.findByText(/shown once/i)).toBeTruthy();
    expect(screen.getByLabelText("Device Bearer token")).toHaveProperty(
      "value",
      "as1_one_time_test_secret",
    );
  });
});
