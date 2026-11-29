import type { SatelliteProduct } from "../../services/api";

export type SatelliteFootprintCollection = {
  collection: GeoJSON.FeatureCollection;
  validCount: number;
  unavailableCount: number;
};

function isPosition(value: unknown): value is number[] {
  return (
    Array.isArray(value) &&
    value.length >= 2 &&
    typeof value[0] === "number" &&
    typeof value[1] === "number" &&
    Number.isFinite(value[0]) &&
    Number.isFinite(value[1]) &&
    value[0] >= -180 &&
    value[0] <= 180 &&
    value[1] >= -90 &&
    value[1] <= 90
  );
}

function isClosedRing(value: unknown): value is number[][] {
  if (!Array.isArray(value) || value.length < 4 || !value.every(isPosition))
    return false;
  const first = value[0]!;
  const last = value.at(-1)!;
  return first[0] === last[0] && first[1] === last[1];
}

function isFootprintGeometry(
  value: unknown,
): value is GeoJSON.Polygon | GeoJSON.MultiPolygon {
  if (!value || typeof value !== "object") return false;
  const geometry = value as { type?: unknown; coordinates?: unknown };
  if (geometry.type === "Polygon") {
    return (
      Array.isArray(geometry.coordinates) &&
      geometry.coordinates.length > 0 &&
      geometry.coordinates.every(isClosedRing)
    );
  }
  if (geometry.type === "MultiPolygon") {
    return (
      Array.isArray(geometry.coordinates) &&
      geometry.coordinates.length > 0 &&
      geometry.coordinates.every(
        (polygon) =>
          Array.isArray(polygon) &&
          polygon.length > 0 &&
          polygon.every(isClosedRing),
      )
    );
  }
  return false;
}

export function buildSatelliteFootprints(
  products: SatelliteProduct[],
): SatelliteFootprintCollection {
  const features: GeoJSON.Feature[] = [];
  for (const product of products) {
    if (!isFootprintGeometry(product.geometry)) continue;
    features.push({
      type: "Feature",
      id: product.id,
      geometry: product.geometry,
      properties: {
        product_id: product.id,
        external_item_id: product.external_item_id,
        collection_id: product.collection_id,
        mission: product.collection_id.startsWith("sentinel-1")
          ? "sentinel-1"
          : "sentinel-2",
      },
    });
  }
  return {
    collection: { type: "FeatureCollection", features },
    validCount: features.length,
    unavailableCount: products.length - features.length,
  };
}

export function geometryBounds(
  geometry: GeoJSON.Geometry,
): [[number, number], [number, number]] | null {
  if (!isFootprintGeometry(geometry)) return null;
  const bounds: [[number, number], [number, number]] = [
    [180, 90],
    [-180, -90],
  ];
  const visit = (value: unknown) => {
    if (isPosition(value)) {
      bounds[0][0] = Math.min(bounds[0][0], value[0]!);
      bounds[0][1] = Math.min(bounds[0][1], value[1]!);
      bounds[1][0] = Math.max(bounds[1][0], value[0]!);
      bounds[1][1] = Math.max(bounds[1][1], value[1]!);
      return;
    }
    if (Array.isArray(value)) value.forEach(visit);
  };
  visit(geometry.coordinates);
  return bounds;
}
