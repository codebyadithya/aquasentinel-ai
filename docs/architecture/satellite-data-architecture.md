# Satellite catalogue architecture

## Scope

Task 07 discovers and catalogs real Copernicus Data Space Ecosystem (CDSE) STAC items. It does not download assets, perform raster processing, create composites or derive environmental indicators. The browser calls the authenticated AquaSentinel API; only the API contacts CDSE.

## Provider

`CopernicusStacClient` uses the configured HTTPS `/v1/` endpoint, defaulting to `https://stac.dataspace.copernicus.eu/v1/`. It reads landing, collection, collection-queryable and item-search resources. Collection IDs are discovered dynamically and filtered to Sentinel-1/2. Sentinel-1 GRD and Sentinel-2 L2A are initial selected defaults when present; L1C and other Sentinel collections appear only when returned by the live provider. Queryable fields are fetched from each selected collection and constrain available filters.

The client uses an HTTP connection pool, 15-second configured timeout, bounded retries with exponential backoff and `Retry-After`, response limits, and a bounded in-process TTL cache. Discovery/search is on-demand, never tied to IoT polling. Search cache keys include the full normalized request. Pagination cursors remain server-side and each returned URL is checked for HTTPS and the configured CDSE host/path before following.

## Search areas and provenance

Three search-area sources are supported: an active `StudyArea`, the current map viewport, or temporary user GeoJSON. The active StudyArea's exact geometry/status is snapshotted. Temporary GeoJSON is validated as WGS 84 Polygon/MultiPolygon and saved only in search history, never as a `StudyArea`. Viewport bounds are persisted as a bbox snapshot. Maximum AOI area is enforced against a conservative spherical estimate of the geometry's bounding envelope; this can reject large sparse polygons and is intentionally conservative.

No sourced Netravati–Gurupura operational boundary is configured. Search requires a user-selected extent. Provisional active study-area searches retain a provisional warning. Temporary extents are never described as verified geography.

## Persistence

`satellite_catalog_items` holds normalized catalog metadata, source metadata, item identity, acquisition time, optional EPSG:4326 MultiPolygon footprint, bbox and discovery/refresh timestamps. A unique provider/collection/item constraint supports idempotent PostgreSQL upserts. `satellite_catalog_searches` attributes interval, filters, extent snapshot, user, result count, page state and provider version to the initiating user. `satellite_catalog_search_results` preserves search-to-product membership and order. These are catalog records, not processing jobs.

## Map

The Satellite Data Explorer reuses MapLibre and the configurable public basemap style. Footprints are GeoJSON outlines/fills and selected results receive a separate outline. They express catalogue coverage only, not raster pixel values. Search extents and loaded items stay synchronized with the result list. A page reports loaded result count and whether a `next` link exists; it does not invent a provider total.

## Scientific limits

Sentinel-1 GRD is a SAR product and Sentinel-2 L2A is surface reflectance. Catalog metadata and footprint display do not derive salinity, conductivity, water quality, groundwater conditions or seawater intrusion. Such analyses are outside Task 07 and need validated processing/methodology.
