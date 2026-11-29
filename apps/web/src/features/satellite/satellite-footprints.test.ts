import { describe, expect, it } from "vitest";
import type { SatelliteProduct } from "../../services/api";
import {
  buildSatelliteFootprints,
  geometryBounds,
} from "./satellite-footprints";

const polygon: GeoJSON.Polygon = {
  type: "Polygon",
  coordinates: [
    [
      [74.18258528814339, 12.574144385838796],
      [75.08985228299524, 12.57555163480923],
      [75.09021225129311, 13.568434978835024],
      [74.40384597023314, 13.567287916869828],
      [74.18258528814339, 12.574144385838796],
    ],
  ],
};

function product(
  id: string,
  collectionId: string,
  geometry: GeoJSON.Geometry | null,
): SatelliteProduct {
  return {
    id,
    provider: "cdse-stac",
    external_item_id: `${collectionId}-${id}`,
    collection_id: collectionId,
    title: null,
    acquired_at: null,
    geometry,
    geometry_status: geometry ? "valid" : "missing",
    bbox: [74.18, 12.57, 75.1, 13.57],
    platform: null,
    product_type: null,
    cloud_cover: null,
    item_url: null,
    normalized_metadata: {},
    source_metadata: {},
    first_discovered_at: "2026-11-25T00:00:00Z",
    last_refreshed_at: "2026-11-25T00:00:00Z",
  };
}

describe("satellite product footprints", () => {
  it("builds GeoJSON features for Sentinel-1 and Sentinel-2 with traceable properties", () => {
    const sentinel1Geometry: GeoJSON.MultiPolygon = {
      type: "MultiPolygon",
      coordinates: [[polygon.coordinates[0]!]],
    };
    const built = buildSatelliteFootprints([
      product("s1-product", "sentinel-1-grd", sentinel1Geometry),
      product("s2-product", "sentinel-2-l2a", polygon),
    ]);

    expect(built.validCount).toBe(2);
    expect(built.unavailableCount).toBe(0);
    expect(built.collection.type).toBe("FeatureCollection");
    expect(
      built.collection.features.map((feature) => feature.geometry?.type),
    ).toEqual(["MultiPolygon", "Polygon"]);
    expect(built.collection.features[0]?.properties).toMatchObject({
      product_id: "s1-product",
      collection_id: "sentinel-1-grd",
      mission: "sentinel-1",
    });
    expect(built.collection.features[1]?.properties).toMatchObject({
      product_id: "s2-product",
      collection_id: "sentinel-2-l2a",
      mission: "sentinel-2",
    });
  });

  it("omits null and invalid geometry without substituting bounding boxes", () => {
    const invalid: GeoJSON.Polygon = {
      type: "Polygon",
      coordinates: [
        [
          [181, 12],
          [182, 12],
          [182, 13],
          [181, 12],
        ],
      ],
    };
    const built = buildSatelliteFootprints([
      product("missing", "sentinel-2-l2a", null),
      product("invalid", "sentinel-1-grd", invalid),
    ]);

    expect(built.collection.features).toHaveLength(0);
    expect(built.unavailableCount).toBe(2);
  });

  it("computes fit bounds from provider geometry coordinates", () => {
    expect(geometryBounds(polygon)).toEqual([
      [74.18258528814339, 12.574144385838796],
      [75.09021225129311, 13.568434978835024],
    ]);
  });
});
