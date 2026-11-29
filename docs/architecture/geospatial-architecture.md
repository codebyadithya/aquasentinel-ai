# Geospatial architecture

## Data model

PostgreSQL/PostGIS stores station points and study-area polygons in EPSG:4326. GeoJSON uses RFC 7946 coordinate order, [longitude, latitude]. PostGIS columns declare SRID 4326 and retain the existing station GiST index. The new study_areas table has its own GiST index and a partial unique index permitting at most one active boundary.

monitoring_stations.location remains nullable. Coordinate state is unverified, verified, or not_applicable. A verified station requires a point, source, verifier, and timestamp. An administrator can place or enter a point, but that action resets it to unverified. A separate verification endpoint records source, method, notes, user, and UTC timestamp.

Study-area records include a Polygon/MultiPolygon normalized to MultiPolygon, a stable slug, source/publisher/URL/access date, licence or restrictions, processing method, verification state, and activation state. Imported geometry starts inactive and can only be draft or provisional. Verification is separate. Activating a new area deactivates the previously active one. Revisions should use new slugs to retain earlier provenance.

Migration 20261123_0004 adds the study-area table and station provenance. It preserves existing station geometry. Existing verified labels without provenance are downgraded to unverified before constraints apply; coordinate values do not change.

## API path

The authenticated geospatial API returns small station GeoJSON features with map-required station fields, device health summaries, and the latest linked reading. Bounding boxes use ST_Intersects against ST_MakeEnvelope(..., 4326), allowing PostGIS to use the station spatial index. Responses are bounded to 1,000 features and paginated. Unverified locations are excluded by default and can be requested only by an administrator.

The map obtains unlocated stations from the ordinary station list and leaves them in the accompanying list. It never assigns them a point. Device state comes from last-seen health, while observations retain sample source and receipt timestamp.

The map presents geographic records only. It does not create hydrological boundaries, infer groundwater conditions, or derive salinity indicators.

## Map client

The protected /app/map route uses MapLibre GL JS. A single configurable style URL is loaded from VITE_MAP_STYLE_URL; changing basemap providers does not change application data services. GeoJSON sources update as API data changes rather than re-creating the map. Viewport queries are debounced and bounded.

The initial camera center is approximately Mangaluru at [74.88, 12.87]. This is a navigation aid from a regional source, not an AOI boundary or monitoring coordinate. The boundary layer is empty until a sourced polygon is imported. Verified points show by default. Administrators can request unverified points, styled separately and labelled provisional.

## Basemap dependency

The development default is OpenFreeMap Liberty. MapLibre's visible attribution control remains enabled; OpenFreeMap identifies OpenStreetMap as its source data and requires attribution. Its public service is provided as-is without an SLA and may change. Production deployment should assess provider terms and operational requirements, including a managed or self-hosted service option. Do not use the public OSM raster tile host as unrestricted infrastructure.

## Migrations

Apply Alembic revisions explicitly after confirming the target database:

    python -m alembic -c apps/api/alembic.ini current
    python -m alembic -c apps/api/alembic.ini upgrade head

Never use metadata.create_all() for deployment. The PostGIS integration test must run against PostgreSQL/PostGIS; SQLite geometry stubs verify API serialization and validation only.
