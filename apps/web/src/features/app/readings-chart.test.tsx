import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import type { Reading } from "../../services/api";
import { MonitorTrendChart } from "./readings-chart";

function reading(
  id: string,
  at: string,
  temperature: number | null,
  valid: boolean,
): Reading {
  return {
    id,
    device_id: "AQUASENTINEL_TEST",
    station_id: null,
    boot_id: "boot-test",
    sequence: Number(id),
    sampled_at_utc: null,
    received_at_utc: at,
    tds_adc_raw: 1200,
    tds_probe_voltage_mv: 318.25,
    water_temp_c: temperature,
    temperature_valid: valid,
    calibration_status: "uncalibrated_voltage_only",
    source: "demo_sample",
    wifi_rssi_dbm: null,
  };
}

const readings = [
  reading("1", "2026-11-25T10:00:00Z", 24.125, true),
  reading("2", "2026-11-25T10:00:03Z", null, false),
  reading("3", "2026-11-25T10:00:06Z", 24.375, true),
  reading("4", "2026-11-25T10:00:09Z", 24.5, true),
];

describe("live monitoring reading charts", () => {
  afterEach(cleanup);
  it("renders recorded voltage with its uncalibrated mV label and no fabricated data", () => {
    render(<MonitorTrendChart field="voltage" readings={readings} />);
    expect(screen.getByLabelText(/TDS probe response over time/)).toBeTruthy();
    expect(
      screen.getByText(
        "Each point is a stored observation; gaps remain visible and values are not interpolated. Times use server receipt timestamps.",
      ),
    ).toBeTruthy();
    expect(document.querySelectorAll(".chart-dot")).toHaveLength(4);
  });

  it("preserves invalid temperature observations as visible gaps in the line", () => {
    render(<MonitorTrendChart field="temperature" readings={readings} />);
    expect(document.querySelectorAll(".chart-dot")).toHaveLength(3);
    expect(document.querySelectorAll(".chart-series-line")).toHaveLength(2);
    expect(screen.getByLabelText(/Water temperature over time/)).toBeTruthy();
  });

  it("shows exact received time, recorded value and source on hover", () => {
    render(<MonitorTrendChart field="temperature" readings={readings} />);
    fireEvent.mouseEnter(screen.getByLabelText(/24\.13/));
    expect(screen.getByRole("status").textContent).toContain("24.13 °C");
    expect(screen.getByRole("status").textContent).toContain("demo sample");
  });

  it("supports zoom in, zoom out and reset controls", () => {
    render(<MonitorTrendChart field="voltage" readings={readings} />);
    fireEvent.click(
      screen.getByRole("button", { name: "Zoom in TDS probe response" }),
    );
    expect(screen.getByText("3 observations shown")).toBeTruthy();
    fireEvent.click(
      screen.getByRole("button", { name: "Zoom out TDS probe response" }),
    );
    expect(screen.getByText("4 observations shown")).toBeTruthy();
    fireEvent.click(
      screen.getByRole("button", { name: "Zoom in TDS probe response" }),
    );
    fireEvent.click(
      screen.getByRole("button", { name: "Reset zoom TDS probe response" }),
    );
    expect(screen.getByText("4 observations shown")).toBeTruthy();
  });

  it("shows an honest empty state when history has no valid measurements", () => {
    render(
      <MonitorTrendChart
        field="temperature"
        readings={[reading("1", "2026-11-25T10:00:00Z", null, false)]}
      />,
    );
    expect(
      screen.getByText("No valid observations in this period."),
    ).toBeTruthy();
  });
});
