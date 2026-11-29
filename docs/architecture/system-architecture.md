# AquaSentinel AI system architecture

## Runtime boundaries

The product is a modular monolith with three independently runnable components. `apps/web` is the React/TypeScript client and calls only same-origin `/api` routes. `apps/api` owns authentication, authorization, validation, persistence, provider adapters, and bounded data APIs. `apps/worker` claims durable PostgreSQL processing jobs and performs selected downloads and geospatial work outside request handlers. PostgreSQL/PostGIS is the system of record; private raster files are stored in a separate persistent volume and referenced by database keys.

The API keeps distinct modules for human sessions, device credentials/telemetry, study areas and stations, satellite catalogue discovery, raster jobs/assets, field observations, assessment readiness, and optional AI narratives. Device Bearer tokens are unrelated to browser sessions. The worker does not apply migrations at startup. The web server reverse-proxies `/api` to FastAPI in container deployment.

## Operational dependencies

PostgreSQL/PostGIS and the API are core dependencies. Worker activity is optional for API startup but required to execute supported raster jobs. Copernicus catalogue metadata uses the public STAC provider; product downloads may require server-side CDSE credentials. Rasterio/compatible GDAL and SNAP GPT are optional processing dependencies. OpenAI interpretation is disabled by default. None of these external providers is required for process liveness.

## Scientific boundaries

The platform records observations, environmental context and derived products with provenance. Current data does not support a regional GALDIT score. Missing factor inputs are not renormalized. Spectral indices, SAR backscatter, elevation and rainfall remain separate from groundwater chemistry. The raw TDS-probe response remains mV until a reviewed calibration supports a separate derived measurement.
