# Geospatial API

All routes require an authenticated application session. Mutating operations are administrator-only and cookie-authenticated changes require the existing CSRF header/cookie pair. The legacy admin bearer credential remains accepted on admin dependencies for compatibility with earlier device/station workflows.

## Study areas

### GET /api/v1/study-areas?active_only=false

Returns up to 100 study areas with GeoJSON geometry and source/verification metadata. Use active_only=true for the active map boundary.

### GET /api/v1/study-areas/{id}

Returns one study area or 404.

### POST /api/v1/study-areas/import

Administrator-only. Accepts JSON with name, unique kebab-case slug, source name/publisher, optional URL and access timestamp, licence/usage restrictions, processing method, verification_status (draft or provisional), and geojson.

GeoJSON accepts a Polygon, MultiPolygon, one-Feature Feature, or one-feature FeatureCollection. The request is limited by MAX_GEOJSON_BYTES (default 2 MiB) and the geometry to 50,000 vertices. CRS declarations must identify WGS 84/EPSG:4326; GeoJSON without a CRS member follows RFC 7946's WGS 84 convention. The service rejects empty/invalid polygons, unclosed rings, and out-of-range coordinates; it does not repair geometry. Polygon input is stored as MultiPolygon. New records are inactive.

### POST /api/v1/study-areas/{id}/verify

Administrator-only. Body: {"verification_method":"...","notes":"..."}. Records the user and UTC timestamp and marks the area verified. Source/licence metadata remains on the study-area record.

### PATCH /api/v1/study-areas/{id}/active?active=true

Administrator-only. Activates a draft-prohibited boundary (provisional or verified only) and deactivates the prior active record in the same transaction. active=false deactivates a boundary.

## Station GeoJSON

### GET /api/v1/geospatial/stations

Returns a GeoJSON FeatureCollection of located stations. Example:

    GET /api/v1/geospatial/stations?west=74.7&south=12.7&east=75.1&north=13.1&limit=250&offset=0

All bbox coordinates are decimal degrees in west, south, east, north order. They must be supplied together and have increasing bounds. Spatial filtering uses ST_Intersects against an EPSG:4326 envelope. limit defaults to 500 and is capped at 1,000.

- include_unverified=false is the default and returns only verified points.
- include_unverified=true is administrator-only; these points retain unverified status.
- include_inactive=false is the default.

Each Feature contains station UUID/code/name, coordinate status/source, associated device count, per-device status/firmware/last contact, aggregate device status, and latest observation time and available reading fields. latest_tds_probe_voltage_mv is the probe response in mV. latest_water_temp_c is null unless temperature_valid is true. latest_sample_source is retained. No device token, user information, or device GPS coordinates are returned.

## Coordinate verification

### POST /api/v1/stations/{station_id}/verify-coordinates

Administrator-only. Body:

    {
      "source": "Documented survey source",
      "source_url": "https://example.org/source",
      "method": "Describe the verification procedure",
      "notes": "Optional field notes"
    }

Values above illustrate schema shape only; replace them with real evidence. The endpoint requires a station point and records the authenticated administrator and UTC time.

Existing GET/POST/PATCH/DELETE /api/v1/stations continue to manage station records. Direct station creation/update cannot mark coordinates verified. Coordinate edits clear prior verification.
