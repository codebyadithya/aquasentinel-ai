import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { IntelligencePage } from "./intelligence-page";

const mocks = vi.hoisted(() => ({
  environmentalReadiness: vi.fn(),
  assessmentMethods: vi.fn(),
  assessmentRuns: vi.fn(),
  samplingSites: vi.fn(),
  fieldSamples: vi.fn(),
  labResults: vi.fn(),
  samplingPlans: vi.fn(),
}));

vi.mock("../../services/api", () => ({ api: mocks }));

const readiness = {
  items: [
    {
      id: "groundwater_chemistry",
      label: "Groundwater chemistry",
      status: "missing",
      count: 0,
      detail: "No records",
    },
  ],
  galdit: {
    status: "not_assessable",
    missing_factors: ["A: conductivity", "L: head"],
    factor_availability: { A: false, L: false },
    note: "No partial score",
  },
  known_limitations: [],
  confidence: null,
};

function renderAt(path = "/app/assessments") {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <IntelligencePage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("environmental intelligence workspace", () => {
  beforeEach(() => {
    mocks.environmentalReadiness.mockResolvedValue(readiness);
    mocks.assessmentMethods.mockResolvedValue([]);
    mocks.assessmentRuns.mockResolvedValue([]);
    mocks.samplingSites.mockResolvedValue([]);
    mocks.fieldSamples.mockResolvedValue([]);
    mocks.labResults.mockResolvedValue([]);
    mocks.samplingPlans.mockResolvedValue([]);
  });
  afterEach(() => {
    cleanup();
    vi.clearAllMocks();
  });

  it("shows missing evidence and refuses an unsupported index", async () => {
    renderAt();
    expect(screen.getByText("Assessment readiness")).toBeTruthy();
    expect(
      await screen.findByText("GALDIT screening is currently not assessable"),
    ).toBeTruthy();
    expect(await screen.findByText("A: conductivity")).toBeTruthy();
    expect(screen.queryByText(/risk score|probability/i)).toBeNull();
  });

  it("renders the field workspace without inventing sites or samples", async () => {
    renderAt("/app/field-data");
    expect(
      await screen.findByRole("heading", { name: "Sampling sites" }),
    ).toBeTruthy();
    expect(screen.getByText(/No sampling sites registered/)).toBeTruthy();
    expect(screen.getByText(/0 samples/)).toBeTruthy();
    expect(screen.getByText(/raw voltage response in mV/)).toBeTruthy();
  });
});
