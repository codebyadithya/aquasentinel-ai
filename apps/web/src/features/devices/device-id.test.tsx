import { describe, expect, it } from "vitest";
import { DEVICE_ID_PATTERN } from "./device-id";

describe("device identifier HTML pattern", () => {
  const expression = new RegExp(`^(?:${DEVICE_ID_PATTERN})$`, "v");

  it("accepts the supported ASCII letters, digits, underscore, dot, colon and hyphen", () => {
    for (const identifier of [
      "AQUASENTINEL_ESP32_01",
      "sensor-2",
      "well.site:1",
    ]) {
      expect(expression.test(identifier)).toBe(true);
    }
  });

  it("rejects characters outside the established identifier set", () => {
    for (const identifier of ["sensor/2", "sensor 2", "sensor@2", ""]) {
      expect(expression.test(identifier)).toBe(false);
    }
  });
});
