import { describe, expect, it } from "vitest";
import { getMapFailureMessage } from "./map-lifecycle";

describe("MapLibre failure reporting", () => {
  it("surfaces worker failures even after the style has loaded", () => {
    expect(
      getMapFailureMessage(
        { error: { message: "Worker failed to load" }, sourceId: "tiles" },
        true,
      ),
    ).toContain("could not finish starting");
  });

  it("ignores recoverable per-source style warnings after startup", () => {
    expect(
      getMapFailureMessage(
        {
          error: { message: "A non-fatal source filter warning" },
          sourceId: "base",
        },
        true,
      ),
    ).toBeNull();
  });

  it("surfaces errors emitted before the style loads", () => {
    expect(
      getMapFailureMessage(
        { error: { message: "Style request failed" } },
        false,
      ),
    ).not.toBeNull();
  });
});
