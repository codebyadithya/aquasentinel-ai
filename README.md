# AquaSentinel AI

### Groundwater evidence and sampling intelligence for coastal water resilience

AquaSentinel AI is an early-stage deep-tech platform prototype focused on bringing groundwater observations, field and laboratory evidence, IoT telemetry, and Earth-observation data into one traceable workspace.

The initial product direction is to help environmental consultancies and groundwater-monitoring organisations organise fragmented evidence, understand data coverage, and plan better field investigations in coastal regions.

> **Project status:** Working prototype. The web application, API, PostGIS database, processing worker, Copernicus catalogue discovery, and classified demo telemetry workflow have been exercised locally. Scientific assessment, regional data readiness, and field validation remain incomplete. This repository does not claim a validated seawater-intrusion prediction system.

---

## Why AquaSentinel AI?

Groundwater monitoring can involve data from separate sources: monitoring devices, field visits, laboratory reports, groundwater-level records, geospatial datasets, and satellite catalogues. When these records are disconnected, it becomes harder to understand where evidence came from, whether it has been reviewed, what is missing, and where further sampling may be useful.

AquaSentinel is being developed around an **evidence-first workflow**:

1. Bring sourced environmental and monitoring records into a shared workspace.
2. Preserve source, time, units, quality, calibration, and review context.
3. Explore spatial and temporal context using geospatial tools and Earth-observation metadata.
4. Make monitoring gaps and missing evidence visible.
5. Support transparent assessment readiness and field-sampling workflows.

The platform is intended to support scientific and operational decisions. It does not replace field measurements, laboratory analysis, hydrogeological expertise, or regulatory review.

## Product capabilities

The table separates capabilities present in the prototype from outputs that have not yet been scientifically or operationally validated.

| Area | Prototype capability | Current boundary |
|---|---|---|
| **Copernicus catalogue** | Discovers Sentinel-1 and Sentinel-2 collection metadata and searches the Copernicus Data Space STAC catalogue. Stores search history and product metadata, including acquisition time and provider footprints. | Catalogue discovery is not image processing. A footprint shows acquisition extent; it does not show a groundwater condition. |
| **IoT device management** | Provisions devices with individual credentials, tracks device contact, and accepts authenticated telemetry. | A software-generated `demo_sample` is not a physical sensor reading. Physical hardware deployment still requires device installation and field testing. |
| **Telemetry ingestion** | Validates incoming readings, preserves source classification, and supports duplicate-safe ingestion and browser telemetry events. | Probe voltage is not calibrated electrical conductivity (EC) or total dissolved solids (TDS). No EC/TDS value is inferred from voltage. |
| **Field and laboratory evidence** | Provides workflows and APIs for field sites, samples, laboratory results, groundwater-level observations, imports, and review records. | Entered coordinates remain unverified until their source and verification method are recorded. The repository contains no verified regional groundwater dataset. |
| **Environmental datasets and raster services** | Includes dataset-source, import, processing-job, raster-catalogue, and tile API workflows. The worker image includes raster-processing dependencies. | A running worker is not evidence that a real regional raster has been processed. No regional raster output is seeded in this repository. Some processing paths require additional external software or source data. |
| **Assessment readiness** | Tracks evidence availability, method profiles, readiness, and assessment records. | Assessment execution is not currently a validated operational model. Runs with missing factors remain not assessable or dependency-blocked; GALDIT is not presented as an intrusion probability. |
| **Sampling plans** | Supports versioned sampling plans and provisional candidate-generation workflows. | Candidates are proposals, not verified sampling sites. Current candidate generation does not have a verified hydrography or land-mask layer and requires field review. |
| **AI-assisted narrative** | Contains an optional evidence-grounded narrative integration point. | AI provider is disabled by default. Without provider credentials, the application uses deterministic readiness-based narrative output; live model-generated scientific findings have not been verified. |

## Demonstrated prototype workflows

The following workflows were exercised in the local development environment on **29 November 2026**:

- **Live satellite catalogue discovery:** the Copernicus Data Space catalogue was reachable, and a Sentinel-2 Level-2A search returned 16 catalogue products with 16 valid provider footprints for the selected viewport and acquisition interval.
- **Product metadata inspection:** a selected product exposed acquisition metadata, cloud-cover metadata, spatial footprint, and available asset descriptions. The product archive was not downloaded or processed as part of this demonstration.
- **Telemetry API ingestion:** one software-only device was provisioned and one synthetic reading was accepted with `source: demo_sample` and `calibration_status: uncalibrated_voltage_only`.
- **Local application startup:** the Docker Compose database, API, web, and worker services started; the API health endpoint and local web application responded successfully.

These are prototype demonstrations, not evidence of a live field deployment, a connected physical ESP32, processed satellite imagery, or validated groundwater conclusions.

## System architecture

```mermaid
flowchart LR
    WEB[React + TypeScript web app]
    DEVICE[ESP32 device or test client]
    API[FastAPI application\nREST + WebSocket]
    DB[(PostgreSQL + PostGIS)]
    CDSE[Copernicus Data Space\nSTAC catalogue]
    WORKER[Background raster worker]
    STORE[(Raster and dataset storage)]

    WEB <--> API
    DEVICE -->|Authenticated telemetry| API
    API <--> DB
    API <-->|Catalogue discovery| CDSE
    API -->|Processing jobs| DB
    DB -->|Queued jobs| WORKER
    WORKER <--> STORE
    WORKER -->|Job and asset metadata| DB
    API -->|Metadata, tiles and records| WEB
```

### Technology stack

| Layer | Technologies |
|---|---|
| Web application | React, TypeScript, Vite |
| Mapping and geospatial UI | MapLibre-based map interface and GeoJSON workflows |
| API | Python, FastAPI, Pydantic |
| Persistence and migrations | PostgreSQL, PostGIS, SQLAlchemy, Alembic |
| Geospatial processing | Rasterio, GDAL, Shapely, PyProj, NumPy and GeoAlchemy2 |
| Background processing | Separate Python worker and Docker Compose services |
| Device integration | ESP32 firmware and authenticated HTTP telemetry API |
| Earth-observation discovery | Copernicus Data Space STAC API |
| Local development | Docker Compose, Node.js and Python |

## Repository structure

```text
.
├── apps/
│   ├── api/          # FastAPI application, migrations and API tests
│   ├── web/          # React and TypeScript frontend
│   └── worker/       # Background processing worker
├── firmware/
│   └── esp32/        # ESP32 firmware project
├── docs/
│   ├── api/          # API contracts and endpoint guidance
│   ├── architecture/ # Architecture, data flow and methodology notes
│   ├── deployment/   # Local deployment guidance
│   ├── development/  # Developer setup guidance
│   ├── ai/           # Evidence-grounded narrative design
│   └── scientific/   # Scientific readiness and limitations
├── scripts/          # Development and preflight utilities
├── compose.yaml      # Local service orchestration
├── package.json      # Workspace scripts
└── .env.example      # Example local configuration (no live credentials)
```

## Run locally with Docker Compose

The documented local workflow below targets Windows PowerShell. Docker Desktop with its Linux container engine must be running.

### 1. Clone the repository

```powershell
git clone https://github.com/codebyadithya/aquasentinel-ai.git
Set-Location aquasentinel-ai
```

### 2. Create a local environment file

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set unique local values for the database password and application tokens. Configure both database URLs to use the same database credentials:

- `DATABASE_URL` uses `127.0.0.1` for host-run development tools.
- `DATABASE_URL_CONTAINER` uses `db` as the hostname for containers in the Compose network.
- `POSTGRES_PASSWORD` must match the password in both URLs.
- Keep `.env` private. Never commit it or paste its contents into an issue, chat, or screenshot.

The example configuration defaults the optional AI provider to `none`. Copernicus public catalogue metadata discovery does not require a Copernicus account; protected product downloads may require separate Copernicus Data Space credentials.

### 3. Start PostGIS

```powershell
docker compose up -d db
```

Wait until the database container reports healthy:

```powershell
docker compose ps db
```

### 4. Apply database migrations

```powershell
docker compose run --build --rm --no-deps api python -m alembic -c apps/api/alembic.ini upgrade head
```

Migrations are explicit; the application does not automatically create tables or apply migrations at startup.

### 5. Build and start the full stack

```powershell
docker compose up -d --build
docker compose ps
```

### 6. Create the first administrator

```powershell
docker compose exec api python -m app.cli.create_admin
```

The administrator is created interactively. There is no default username or password.

### 7. Open the application

| Service | Local URL |
|---|---|
| Web application | http://127.0.0.1:5173 |
| API liveness | http://127.0.0.1:8000/health |
| API readiness | http://127.0.0.1:8000/ready |
| Interactive API documentation | http://127.0.0.1:8000/docs |

For additional Windows and host-run development instructions, see `docs/development/windows-setup.md` and `docs/deployment/local-deployment.md`.

## Configuration and security notes

- `.env` is local-only and must never be committed. `.env.example` contains placeholders and safe development defaults, not production credentials.
- ESP32 device credentials are individual to each provisioned device. A device token is returned at provisioning and should be stored securely; do not share it in screenshots or logs.
- The firmware `secrets.h` file is local-only. Use the provided example header where applicable; do not commit a populated secrets file.
- Use HTTPS, secure cookie settings, managed secrets, database backups, monitoring, and a reviewed deployment configuration before exposing the service beyond a trusted local development environment.
- The Compose setup is intended for local development and demonstration, not as a production deployment recipe.

## Scientific and data-integrity principles

AquaSentinel is designed to preserve the difference between a data record and a scientific conclusion.

- **Provenance matters:** retain source, timestamp, units, location, quality, calibration, and review information wherever the workflow supports it.
- **Synthetic data stays labelled:** `demo_sample` and `simulated` records must not be described as field or laboratory observations.
- **Voltage is not salinity:** an uncalibrated TDS-probe voltage is not calibrated EC or TDS and is not proof of seawater intrusion.
- **Satellite imagery is contextual evidence:** Sentinel catalogue metadata, spectral products, and surface indicators do not directly measure groundwater salinity.
- **A catalogue footprint is not a processed raster:** discovery, download, processing, and interpretation are separate stages.
- **Missing inputs stay missing:** incomplete evidence must not be converted into an intrusion probability or a definitive assessment score.
- **Sampling candidates require review:** a generated candidate is a proposed investigation location, not an existing or verified monitoring site.

## Validation status

The following checks passed in the local development environment during the prototype verification cycle on 29 November 2026:

| Check | Result |
|---|---:|
| Frontend automated tests | 40 passed across 13 test files |
| Frontend TypeScript type check | Passed |
| Frontend lint | Passed |
| Frontend formatting check | Passed |
| Frontend production build | Passed (with a non-blocking large-chunk warning) |
| API tests | 91 passed, 1 skipped |
| Worker tests | 9 passed |
| Python dependency consistency (`pip check`) | No broken requirements reported |
| Docker Compose smoke check | Database and API healthy; web returned HTTP 200; worker started |

These checks validate software behavior exercised by the test suite and local smoke tests. They do not establish scientific model accuracy, field reliability, regional data completeness, or production readiness.

## Roadmap

1. **Field validation:** connect and test physical ESP32 monitoring devices, establish calibration procedures, and collect reviewed field and laboratory observations.
2. **Regional evidence foundation:** configure a source-verified coastal study-area boundary and integrate documented regional groundwater datasets with clear licensing and provenance.
3. **Environmental processing:** validate end-to-end ingestion and processing of selected satellite and environmental datasets, with reproducible outputs and quality checks.
4. **Decision-support validation:** implement and independently validate assessment execution using complete, locally appropriate hydrogeological and water-quality evidence.
5. **Sampling intelligence:** improve candidate generation with verified hydrography, access, land constraints, field review, and feedback from domain experts.
6. **AI evaluation:** activate an optional model provider only after evidence snapshots, evaluation criteria, source validation, and safe failure handling are in place.
7. **Pilot deployment:** work with environmental consultancies and groundwater-monitoring organisations to evaluate operational fit in coastal Karnataka.

## Intended users and product direction

**Initial target users**

- Environmental and hydrogeological consultancies.
- Groundwater-monitoring organisations and research teams.
- Industrial water and environmental-management teams.

**Business direction:** B2B SaaS, with a potential combination of monitoring-workspace subscriptions and implementation or data-service support. This is a product direction under development, not a statement of existing customers, revenue, or commercial traction.

**Initial geography:** Coastal Karnataka, India. A Netravati–Gurupura focus is a proposed pilot direction; a verified operational study-area boundary and complete regional evidence base are not yet configured in this prototype.

## Documentation

- `docs/architecture/system-architecture.md` — system architecture
- `docs/architecture/data-flow.md` — evidence and processing data flow
- `docs/architecture/assessment-methodology.md` — assessment inputs and scientific requirements
- `docs/scientific/scientific-readiness.md` — scientific readiness and current limitations
- `docs/api/iot-api.md` — device provisioning and telemetry contracts
- `docs/api/satellite-catalogue-api.md` — Copernicus catalogue API
- `docs/api/environmental-intelligence-api.md` — field, assessment, and sampling APIs
- `docs/ai/evidence-grounded-analysis.md` — optional evidence-grounded narrative design

## Demo

A short product demonstration video should be linked here once a stable, shareable video URL is available.

## License

Check the repository root for a `LICENSE` file before reusing any part of this project. If no license file is present, the project is not being offered under an open-source license; do not assume permission to reuse, redistribute, modify, or commercially deploy the code. The project owner should choose and add a license before accepting external contributions or granting reuse rights. Third-party dependencies remain subject to their own licenses.

---

**AquaSentinel AI — From environmental evidence to better water decisions.**
