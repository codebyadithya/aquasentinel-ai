# GeoJSON study-area import guide

Import only a boundary with an identifiable source, publisher, licence/usage terms, source access date when known, and documented processing method. Do not digitise a production polygon from a screenshot or use an entire basin as a substitute for the operational estuary.

## Accepted format

- RFC 7946 GeoJSON in WGS 84 / EPSG:4326.
- Coordinates are [longitude, latitude].
- Geometry must be Polygon or MultiPolygon; a Feature or one-feature FeatureCollection is also accepted.
- Polygon rings must be closed, have at least four positions, and form valid non-empty topology.
- Coordinates must be within longitude [-180, 180] and latitude [-90, 90].
- Maximum body size defaults to 2 MiB (MAX_GEOJSON_BYTES); maximum boundary vertices is 50,000.
- If a non-standard crs member is present, it must declare EPSG:4326/CRS84/WGS 84. Do not submit projected coordinates without transformation and documented method.

Invalid boundaries are rejected without automatic repair. The API stores Polygon input normalized to MultiPolygon. Imports are draft or provisional and remain inactive until an administrator deliberately verifies (if evidence permits) and activates them.

## Import workflow

1. Obtain and preserve the original source dataset and licence.
2. Confirm that it represents the operational estuary/coastal freshwater region, not a complete river catchment.
3. Transform to EPSG:4326 with a documented GIS operation if needed; ensure [longitude, latitude] ordering.
4. In /app/map, open Boundary management → Import a sourced GeoJSON boundary.
5. Enter source and processing metadata, paste the GeoJSON, and submit. The API validates geometry and stores it inactive.
6. Review the map, source metadata, and scope. Use a new slug for a revised source/version; earlier records remain available.
7. An administrator records verification only after appropriate review, then activates a provisional or verified boundary.

No example boundary coordinates are included because no verified operational polygon is configured. The map should show “Study-area boundary not configured” until a real source is imported.

The API endpoints are POST /api/v1/study-areas/import, POST /api/v1/study-areas/{id}/verify, and PATCH /api/v1/study-areas/{id}/active?active=true. See the geospatial API documentation.
