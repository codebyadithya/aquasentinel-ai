# AquaSentinel AI

**Coastal Freshwater Monitoring & Intrusion Vulnerability Assessment Platform**

AquaSentinel AI is a coastal freshwater monitoring and geospatial environmental intelligence platform. It combines ESP32 telemetry, sourced hydrogeological and laboratory records, geospatial context, and Copernicus satellite-product discovery to support careful monitoring and environmental analysis. The initial pilot geography is the Netravati–Gurupura estuarine and coastal freshwater region in Karnataka, India.

The platform is a modular monorepo: React/TypeScript/Vite frontend, FastAPI API, PostgreSQL/PostGIS database, and a separately run database-backed processing worker. It does not currently contain a verified operational boundary or regional groundwater dataset. Scientific assessment and pilot readiness are distinct from software implementation; see [scientific readiness](docs/scientific/scientific-readiness.md).

## Capabilities

- Human accounts, HTTP-only sessions, role-based API authorization, device provisioning, authenticated telemetry and live monitoring.
- Station and sourced study-area management with coordinate verification and MapLibre mapping.
- Copernicus Data Space STAC collection/product discovery and provenance-aware search history.
- Explicit product download/processing jobs, worker leases, private raster storage, environmental layers and authenticated raster APIs, where dependencies and inputs are available.
- Hydrogeological sites, field samples, laboratory results, groundwater levels, calibration review, readiness reports, GALDIT profile governance, and versioned coverage-gap sampling plans.
- Optional, server-side evidence narrative adapter, disabled by default.

No fake observations or regional raster assets are seeded. A catalogue item is not a processed image. Spectral indices, backscatter, elevation, rainfall and uncalibrated TDS-probe response are not groundwater salinity measurements. GALDIT is not an intrusion probability; incomplete factors do not produce a score.

## Architecture

```text
ESP32 ──authenticated readings──> FastAPI ──> PostgreSQL/PostGIS
                                      │                │
React app <── REST/WebSocket ────────┘                └──> durable processing jobs
                                                           │
Copernicus STAC ──metadata/search──> API                  worker
                                                           │
                                                   private raster storage
                                                           │
React/MapLibre <── authenticated tile/metadata APIs ──────┘
```

See [system architecture](docs/architecture/system-architecture.md) and [data flows](docs/architecture/data-flow.md). Database migrations are explicit. No service runs `create_all()` or auto-applies migrations at startup.

## Local setup (Windows PowerShell)

Prerequisites: Python 3.12 or 3.13, Node.js 22.12+ with npm 10.9+, and Docker Desktop with Compose. Do not use the example passwords as local credentials.

1. From the repository root, copy `.env.example` to `.env`. Configure local and Compose database URLs and unique passwords. Keep `.env` private.
2. Start PostGIS and explicitly apply migrations before starting the full stack:

```powershell
docker compose up -d db
docker compose run --build --rm --no-deps api python -m alembic -c apps/api/alembic.ini upgrade head
docker compose up -d --build
docker compose exec api python -m app.cli.create_admin
```

The administrator is created interactively; there is no default account. Open <http://127.0.0.1:5173>. API liveness: <http://127.0.0.1:8000/health>; database/PostGIS readiness: <http://127.0.0.1:8000/ready>; API docs: <http://127.0.0.1:8000/docs>. Admin integration status: `/api/v1/system/status`.

For host-run development, exact PowerShell commands and optional worker setup are in [local deployment](docs/deployment/local-deployment.md) and [Windows setup](docs/development/windows-setup.md). To let an ESP32 reach FastAPI over a trusted private hotspot, explicitly set `API_BIND_ADDRESS=0.0.0.0` and use the laptop's current IPv4 address from `ipconfig`. Do not disable the firewall or expose the service publicly.

## Optional configuration

- **CDSE catalogue:** public metadata discovery does not need account credentials. Product downloads may require `CDSE_USERNAME` and `CDSE_PASSWORD` in server-only `.env`.
- **Raster processing:** Rasterio/compatible GDAL support is an optional worker extra; Sentinel-1 requires separately installed ESA SNAP GPT configured with `SNAP_GPT_PATH`.
- **AI narrative:** set `AI_PROVIDER=openai` and a server-side `OPENAI_API_KEY` only if needed. The default is `none`; core functions remain available without AI.
- **Field science:** sourced/verified AOI, shoreline, aquifer, well, chemistry, groundwater-level and calibration inputs are not included.

The read-only diagnostic command is `\.venv\Scripts\python.exe scripts/preflight.py`. It reports required tooling, DB/PostGIS, migration state when reachable, optional processing services and data-readiness limitations. It never changes the database or creates secrets.

## Verification

Run the non-destructive release suite with:

```powershell
\.venv\Scripts\python.exe scripts/verify_release.py
```

It runs Python compilation, API and worker tests, package consistency, Alembic head check, frontend tests, typecheck, ESLint, build and formatting. Ruff and audit tools are run when available; network-backed npm audit is opt-in. A migration-head check is not evidence of a successful live migration. PostGIS integration tests require an explicitly configured disposable database.

## Data and scientific integrity

- The existing TDS board is uncalibrated; report `TDS probe response (mV)`. Do not relabel as EC, TDS ppm, or salinity.
- Satellite products observe surface conditions; they do not directly measure groundwater salinity.
- DEM is a surface model. CHIRPS is gridded rainfall context. NDWI/MNDWI are spectral water indicators; NDVI is vegetation context; calibrated SAR describes backscatter.
- There is no verified operational study-area boundary, no local approved GALDIT rating profile, and no independent regional field validation.
- Candidate points are survey proposals, not verified accessible wells or contamination sites.

Read [scientific readiness](docs/scientific/scientific-readiness.md), [field-validation roadmap](docs/scientific/field-validation-roadmap.md), and [data readiness methodology](docs/assessment/data-readiness-and-validation.md).

## Deployment and backup

`compose.yaml` provides local PostgreSQL/PostGIS, API, worker and web services with persistent database and private raster volumes. `compose.production.yaml` removes host port publishing and expects a pre-created network shared with a TLS reverse proxy. It is a deployment starting point, not production certification. See [production guidance](docs/deployment/production-deployment.md), [environment settings](docs/deployment/environment-configuration.md), and [backup/restore](docs/deployment/database-backup-and-restore.md).

## Source layout

- `apps/api/` — FastAPI routes, domain services, SQLAlchemy models and reviewed Alembic migrations.
- `apps/web/` — React app, reusable UI, authenticated workflows and maps.
- `apps/worker/` — processing, data ingestion, raster algorithms and job runner.
- `firmware/` — repository copy of ESP32 firmware and safe example settings.
- `assets/` — approved branding sources and guidance.
- `docs/` — architecture, API, data, science and operational procedures.
- `scripts/` — read-only preflight, release verification, backup/restore, and source packaging.

No browser screenshots are included because Task 10 did not perform authenticated visual browser review. Current release gates are listed in [MVP release checklist](docs/deployment/mvp-release-checklist.md).
