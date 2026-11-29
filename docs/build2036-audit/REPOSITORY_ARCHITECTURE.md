# Repository and architecture audit

## Inventory

After excluding nested dependency folders, build output, caches, runtime data and archives, the repository contains approximately **175 executable/source files** and **280 non-generated project files** under the audit's path/extension filter. Source counts: Python 105, TSX 42, TypeScript 14, CSS 8, C/C++ headers 2, Arduino `.ino` 1, HTML 1, JavaScript 1, MJS 1. Counts are a reproducible file inventory, not a measure of completeness.

| Path                                                 | Purpose                                                                                                                                                                             |
| ---------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `apps/web/`                                          | React 19, TypeScript and Vite UI; protected application shell and feature modules. `src/app/App.tsx` defines routes; `src/services/api.ts` centralizes same-origin requests.        |
| `apps/api/app/api/`                                  | FastAPI routers for auth, dashboard, device/station, telemetry, readings, geospatial, satellite, processing, field evidence and system status. `app/main.py` registers the routers. |
| `apps/api/app/models/`                               | SQLAlchemy models for users/sessions, stations/devices/readings, study areas, satellite catalogue, processing/assets/environmental datasets and field/assessment/planning records.  |
| `apps/api/app/services/`                             | Session/device security, telemetry fan-out, health, GeoJSON validation, STAC provider, raster storage, durable job queue, deterministic readiness, and optional evidence narrative. |
| `apps/api/migrations/versions/`                      | Seven sequential Alembic revisions, `20261123_0001` through `20261124_0007`. Current single repository head is `20261124_0007`.                                                     |
| `apps/api/tests/`                                    | API and service tests; most application DB fixtures use in-memory SQLite with geometry stubs. `test_postgis_integration.py` is conditional on `AQUASENTINEL_TEST_DATABASE_URL`.     |
| `apps/worker/worker/`                                | Persistent database job runner, CDSE downloader, CHIRPS adapter, Sentinel-1 SNAP graph, Sentinel-2 indices/COG helpers and dependency detection.                                    |
| `apps/worker/tests/`                                 | Worker tests including SNAP graph and Rasterio-dependent raster/CHIRPS tests.                                                                                                       |
| `firmware/esp32/AquaSentinel_ESP32_IoT_Firmware_V1/` | Repository Arduino sketch and example/local secrets headers. The real `secrets.h` is ignored and must not be published.                                                             |
| `assets/branding/`, `apps/web/public/branding/`      | Supplied identity, source artwork, guidelines, and frontend copies.                                                                                                                 |
| `docs/`                                              | Architecture, API contracts, setup, geospatial, satellite, raster, field/scientific and deployment guidance.                                                                        |
| `scripts/`                                           | Read-only preflight, release checks, source packaging and database backup/restore utilities.                                                                                        |
| `data/`                                              | README placeholders only in `aoi`, `raw`, `processed`, and `temporary`; no source AOI/data files found.                                                                             |

Important roots: `README.md`, `AGENTS.md`, `CHANGELOG.md`, `.env.example`, `.gitignore`, `pyproject.toml`, `package.json`, `package-lock.json`, `compose.yaml`, `compose.production.yaml`.

## Entry points and start path

- Browser entry: `apps/web/index.html` → `apps/web/src/main.tsx` → `apps/web/src/app/App.tsx`.
- API entry: `apps/api/app/main.py`, served by Uvicorn on container port 8000. Liveness is `GET /health`; readiness is `GET /ready`.
- Worker entry: `apps/worker/worker/runner.py`; it polls and claims database jobs. It is separately launched by Compose/CLI, not an in-memory API task.
- Firmware entry: `firmware/esp32/AquaSentinel_ESP32_IoT_Firmware_V1/AquaSentinel_ESP32_IoT_Firmware_V1.ino`.
- Local Compose: PostGIS, API, worker, Nginx-served built frontend. DB is bound to loopback. API binding defaults loopback and can be configured for the private LAN for ESP32 access.
- Host frontend Vite proxies `/api` and `/health` to `http://127.0.0.1:8000` (`apps/web/vite.config.ts`).

## Main architecture

```mermaid
flowchart LR
  Browser[React + TypeScript + Vite] -->|same-origin REST + cookie| API[FastAPI modular monolith]
  Browser -->|session-cookie WebSocket| API
  Browser -->|MapLibre styles/tiles + visible attribution| Base[OpenFreeMap provider]
  API -->|SQLAlchemy 2 / Psycopg 3| DB[(PostgreSQL + PostGIS)]
  API -->|public metadata search| STAC[CDSE STAC v1]
  API -->|persist job| DB
  Worker[Database-backed worker] -->|claim / heartbeat / result| DB
  Worker -->|authenticated download when configured| CDSE[CDSE OData]
  Worker -->|CHIRPS source adapter| CHIRPS[Climate Hazards Center]
  Worker -->|optional SNAP GPT| SNAP[ESA SNAP]
  API -->|private local storage keys| Files[(Persistent raster storage)]
  Worker --> Files
  Browser -->|authenticated tile/download API| API
  ESP32[ESP32 firmware] -->|Bearer device token + JSON| API
```

## Device-to-dashboard flow

```mermaid
sequenceDiagram
  participant E as ESP32
  participant R as POST /api/v1/readings
  participant P as PostgreSQL
  participant H as In-process telemetry hub
  participant W as Live Monitoring UI
  E->>R: Authorization Bearer + device_id/boot_id/sequence and raw measurements
  R->>R: hash token lookup, active-device and payload/source/range validation
  R->>P: idempotent insert on device + boot + sequence; update last-seen
  P-->>R: committed row or existing duplicate
  R->>H: publish only for newly inserted row, after commit
  H-->>W: bounded WebSocket event (loss possible under disconnect/backpressure)
  W->>R: REST snapshot/history on socket connect/reconnect
```

Implementation anchors: `apps/api/app/api/readings.py::ingest_reading` and `list_readings`; `apps/api/app/api/dependencies.py::authenticated_device`; `apps/api/app/services/telemetry.py::TelemetryHub`; `apps/api/app/api/telemetry.py::telemetry_websocket`; `apps/web/src/features/monitor/monitor-page.tsx`; dashboard aggregation in `apps/api/app/api/dashboard.py`.

## Satellite discovery and processing flow

```mermaid
flowchart LR
  UI[Satellite Data Explorer] -->|authenticated POST search + explicit AOI| S[api/satellite.py]
  S -->|collections/queryables/search| C[CopernicusStacClient]
  C --> STAC[CDSE STAC /v1]
  S -->|normalized item upsert + ordered search results| DB[(catalogue/search tables)]
  UI -->|explicit process submission| J[processing job API]
  J --> DB
  Worker -->|SKIP LOCKED claim + lease| DB
  Worker -->|resolve exact OData identity / stream| O[CDSE OData, configured credentials]
  Worker -->|Sentinel-2 processing or Sentinel-1 SNAP| Raster[Raster/COG outputs]
  Worker -->|metadata + opaque storage key| DB
  Worker --> Files[(private storage)]
  UI -->|authenticated metadata/tile request| API[FastAPI processing routes]
  API --> Files
```

Implemented but not fully verified: live STAC catalogue search was previously reported; this audit did not repeat it. Worker code supports explicit CHIRPS ingestion and Sentinel processing; the active host lacks Rasterio and SNAP. The database/API could not be reached, so current product/job/asset records and tile output were not inspected.

## Evidence-to-sampling flow

```mermaid
flowchart TD
  Site[Field site with provenance and optional verified point] --> Sample[Field sample + medium/time]
  Sample --> Lab[Lab results with method, original value/unit, qualifier]
  Site --> Level[Groundwater level + reference elevation/datum]
  Telemetry[IoT readings; raw mV, temperature, source] --> Readiness[Readiness service]
  Raster[Actual sourced environmental assets] --> Readiness
  Lab --> Readiness
  Level --> Readiness
  Readiness --> GALDIT{All six factors + approved profile?}
  GALDIT -->|No| NotAssessable[not_assessable; no index]
  Readiness --> AOI[Explicit temporary or verified AOI]
  AOI --> Candidate[Coverage-gap candidate generation]
  Site --> Candidate
  Candidate --> Review[Candidate survey locations; field/access verification required]
```

Key code: `apps/api/app/services/environmental_intelligence.py::readiness_report` and `galdit_index`; `apps/api/app/api/environmental_intelligence.py::submit_assessment` and `generate_sampling_candidates`; `apps/api/app/models/environmental_intelligence.py`.

## Configuration and external systems

Core: `DATABASE_URL` must be `postgresql+psycopg`; Compose `POSTGRES_*`/container URL; `APP_ENV`; web origin/cookie/CSRF settings; device freshness thresholds; `VITE_MAP_STYLE_URL`; API and web bind/ports; private storage root/limits; worker ID/lease/poll settings.

Optional: public CDSE STAC base URL; server-only `CDSE_USERNAME`/`CDSE_PASSWORD` for downloads; `SNAP_GPT_PATH`; `AI_PROVIDER` default `none`, and server-only OpenAI key/model when enabled. CHIRPS is public-source download. No Redis service exists; jobs are persisted/claimed in PostgreSQL. The web MapLibre basemap is external and is cartographic context, not a hydrography dataset.
