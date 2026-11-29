# AquaSentinel AI Engineering Instructions

## Project identity

AquaSentinel AI is the Coastal Freshwater Monitoring & Intrusion Vulnerability Assessment Platform. Its initial pilot geography is the Netravati–Gurupura estuarine and coastal freshwater region in Karnataka, India. Build for maintainability, scientific credibility, security, and future scale.

## Permanent technology direction

- Frontend: React, TypeScript, Vite, Tailwind CSS, shadcn/ui, React Router, TanStack Query, MapLibre GL JS, and Apache ECharts.
- API: Python 3.12+, FastAPI, Pydantic, SQLAlchemy 2, and Alembic.
- Database: PostgreSQL with PostGIS.
- Persistence: synchronous SQLAlchemy 2.x sessions with Psycopg 3, GeoAlchemy2 spatial types, and Alembic migrations. Schema changes use reviewed migrations; never substitute `Base.metadata.create_all()` or run destructive migrations automatically.
- Geospatial: GeoPandas, Rasterio, Shapely, GDAL, and NumPy. Add heavy native dependencies only when a task needs them.
- Background processing: Redis with Celery or a justified compatible worker architecture.
- Infrastructure: Docker, Docker Compose, Git, and GitHub.
- Use a modular monolith with independently runnable web, API, and worker components. Avoid unnecessary microservices.

## Branding

Use the supplied assets in `assets/branding/source/` and their exact frontend copies in `apps/web/public/branding/`. Never invent replacement logo art, recolour, crop, stretch, or distort it. Preserve proportions and use accessible alternative text. Follow `assets/branding/brand-guidelines.md`.

## Architecture boundaries

Keep frontend presentation and client services separate from API routes, schemas, repositories, database models, and domain services. Keep satellite/geospatial work in the worker and environmental assessment modules. Do not add unrelated layers or duplicate frameworks. Keep all provider credentials server-side.

## Database and migrations

Use PostgreSQL/PostGIS for persistent spatial and telemetry data. Configure SQLAlchemy with the explicit `postgresql+psycopg` driver. Keep connection strings in ignored local `.env` and never log them. Store coordinates in SRID 4326, allow missing/unverified locations, and preserve source timestamps and provenance. Device/boot/sequence is the sensor-reading idempotency key. Review Alembic revisions before applying; keep upgrades and downgrades explicit. Never remove Docker volumes or automatically import legacy data.

## Scientific integrity

- Never fabricate observations, station coordinates, AOI boundaries, satellite products, accuracy claims, or field results.
- Preserve data provenance, source, timestamps, and quality metadata. Distinguish measured observations, derived indicators, exploratory assessments, and recommendations.
- Satellite surface observations do not directly measure underground groundwater salinity.
- An uncalibrated TDS module's voltage is not calibrated EC or verified TDS, and does not uniquely identify seawater intrusion.
- Demonstration IoT samples must not be represented as regional field observations. Candidate monitoring locations require field verification.

## Geolocation and satellite data

Use verified geographic inputs only. Preserve satellite acquisition time separately from processing time and retain source product metadata. Copernicus Data Space Ecosystem is the planned provider. Use the configured primary STAC endpoint and temporary fallback; validate catalogue availability when implementing provider integration. Do not expose OAuth secrets to the browser.

## IoT and hardware

Preserve working hardware behavior unless the task specifically requires a documented change. Validate API schemas, retain device IDs and boot-session IDs, handle duplicate readings, and track freshness and quality. The current prototype payload includes `device_id`, `boot_id`, `sequence`, `tds_adc_raw`, `tds_probe_voltage_mv`, `water_temp_c`, `temperature_valid`, `calibration_status`, and `source`; optional metadata must remain backward-compatible. Device credentials are individual high-entropy Bearer tokens: persist only a cryptographic digest, show a token once during provision/rotation, and never expose token material or hashes in logs or device APIs. Protect administrative APIs with the separate local `ADMIN_API_TOKEN`. The demonstration device remains `demo_sample` and geographically unassigned until explicit verified assignment. Sensor voltage stays in millivolts, not calibrated conductivity or salinity. The repository firmware uses GPIO34/GPIO18, 12-bit ADC, 31-sample median filtering and `ADC_2_5db`; keep retries bounded and reuse boot/sequence for retries. The in-process telemetry hub publishes only after successful database commit, uses bounded client queues, and must not block ingestion. Its development WebSocket credential is temporary and the endpoint rejects connections when it is absent.

## Security

Never commit real credentials, local `.env` files, `secrets.h`, databases, or downloaded private data. Validate user input, keep secrets server-side, and do not weaken firewall or network protections. `.env.example` and `secrets.example.h` contain placeholders only.

## Frontend experience direction

Future frontend tasks should be professionally art-directed for environmental DeepTech, with strong typography, hierarchy, reusable design tokens, responsive desktop/laptop layouts, accessibility, and polished focus/hover/loading states. Use restrained scroll reveals, transitions, and parallax only where they aid orientation. Respect reduced-motion preferences and map/rendering performance. Keep analytical maps and data visualisations geometrically truthful; do not use parallax or animation that distorts interpretation. These requirements guide later UI tasks and do not justify adding effects to a backend task.

## Engineering workflow

1. Inspect the repository, relevant code, current Git state, and applicable local instructions before editing.
2. Make small, bounded changes that preserve completed functionality and user data.
3. Add appropriate automated checks for each task and actually execute them. Report exact commands and outcomes; never claim an unrun check passed.
4. Update relevant documentation alongside behavior.
5. Report changed files, dependencies, checks run, and limitations. Do not commit or publish without explicit instruction.

### Implemented frontend conventions (Task 04)

- Keep design tokens centralized in `apps/web/src/styles/tokens.css`; use sampled artwork values `#08304C`, `#14A3A5`, and `#022B47` as brand tokens. Interface neutrals are recommendations, not additional logo colors.
- Keep global rules in `styles/index.css`, the branded landing page in `styles/site.css`, and the development showcase in `styles/showcase.css`. Reuse `components/ui/` primitives rather than introducing per-page copies.
- Serve the approved wordmark and standalone symbol from `/branding/`; preserve proportions and accessible alt text. Do not substitute or recreate artwork.
- Motion uses the single `motion` dependency imported from `motion/react`. Wrap the app in `MotionConfig reducedMotion="user"`. Use `Reveal` for one-time, subtle viewport reveals and `Parallax` only for decorative abstract artwork. Respect reduced motion and protect data visualization integrity.
- `/__design-system` is registered only in Vite development builds. Never add fabricated data to the showcase or present it as live platform content.
- Use semantic sections with valid `aria-labelledby` references, visible keyboard focus, labelled icon-only controls, and the existing Radix primitives. Preserve responsive containers and tokens.
- See `docs/ui/design-system.md` and `docs/ui/motion-guidelines.md` for component, responsive, animation, and future MapLibre camera conventions.

## Human application identity (Task 05)

- Human accounts and HTTP-only browser sessions are separate from ESP32 device tokens and the legacy `ADMIN_API_TOKEN`. Never replace or accept a human cookie as device authentication.
- Hash human passwords with Argon2id. Session secrets are opaque, short-lived, revocable and persisted only as SHA-256 hashes. Do not store them in browser storage, logs or URLs.
- Protect browser mutations with the configured same-site CSRF cookie/header pair and validate the configured web Origin. Cookies are `HttpOnly`, `SameSite=Strict`, and `Secure` in production.
- Enforce `admin`, `operator`, and `viewer` permissions in FastAPI dependencies as well as the UI. Admin user changes/deactivation revoke sessions. There is no public signup or multi-tenant authorization.
- Bootstrap the first admin only through the interactive `python -m app.cli.create_admin` command. Never introduce default credentials. Temporary passwords and device tokens are returned once and should be held only transiently for display/copy.
- Frontend services use the same-origin `/api` proxy and include cookies; do not add tokens to localStorage/sessionStorage or WebSocket URLs. Query/cache data must come from real APIs, with explicit empty and unavailable states rather than fake measurements.
- The browser telemetry WebSocket uses the authenticated session cookie and Origin validation. The development subprotocol credential is disabled outside development. The current in-process event hub is bounded and non-durable; refresh REST history after reconnect.
- Preserve observed sample source, server receipt time and measurement units. Label probe response in mV, retain demo/field/lab/simulated distinctions, and do not infer EC, TDS ppm, salinity or seawater intrusion.
- Apply Alembic revision `20261123_0003` explicitly after checking readiness. Never create schema with `metadata.create_all()`, reset the database, or automatically downgrade user data.
- For routes, schemas, session/cookie behavior and startup procedure, consult `docs/architecture/user-authentication.md`, `docs/api/auth-users-dashboard.md`, and `docs/development/application-setup.md`.

## Geospatial foundation (Task 06)

- Store geographic data as EPSG:4326 PostGIS geometry. GeoJSON coordinates are always [longitude, latitude]. Use explicit SRIDs in geometry construction and spatial predicates.
- Do not invent the Netravati–Gurupura operational study boundary, station positions, or device GPS. The currently configured state is no boundary. The initial Mangaluru camera center is a viewport hint only.
- Keep operational estuary/coastal area distinct from full river catchments and formally delineated basins. A map illustration is not a downloadable GIS boundary. Preserve source, publisher, URL, access date, licence/restrictions, and processing method for imported study areas.
- Imported boundaries are never automatically verified or activated. Verify only with documented review; source/method, verifying user and UTC timestamp are required. Revisions should retain the earlier record by using a new slug.
- Station points are optional. Map placement or typed coordinates remain unverified; a separate administrator verification action records provenance. Coordinate updates clear prior verification.
- Use PostGIS spatial filtering (GiST-index-compatible predicates such as ST_Intersects) for map bounding boxes. Keep GeoJSON output bounded and expose only map-relevant station/device/observation summaries.
- Show verified station locations by default; unverified points are administrator-only and visually distinguished. Keep unlocated stations in the list without assigning a map coordinate. Device status is based on actual last-seen telemetry and station association.
- MapLibre uses configurable VITE_MAP_STYLE_URL and must keep provider attribution visible. Public basemap availability/terms are external dependencies; never expose private provider keys. Basemap river/coastline artwork is not validated hydrography.
- Read `docs/architecture/geospatial-architecture.md`, `docs/api/geospatial-api.md`, `docs/geospatial/study-area-data-sources.md`, and `docs/geospatial/geojson-import-guide.md` before geospatial work. SQLite geometry stubs are not evidence of PostGIS correctness.

## Copernicus catalogue discovery (Task 07)

- The backend alone contacts CDSE STAC. Use HTTPS `/v1/`, dynamically discover Sentinel collections/queryables, and never use the deprecated `/stac` endpoint. Do not put provider credentials in browser code; public catalogue metadata search needs no OAuth token.
- Render filters only when the live selected collection(s) advertise those queryable fields. Build structured allow-listed `query` values; never accept raw CQL or provider URLs from users. Keep result counts honest: distinguish loaded results from unavailable provider totals and follow only validated same-host HTTPS `next` links.
- Require a search extent. Use an active sourced StudyArea, explicit map viewport bbox, or temporary validated WGS 84 geometry. Persist the exact extent snapshot and source. Temporary geometry is search history only; it must not become a configured/verified AOI. No operational Netravati–Gurupura boundary is currently configured.
- Preserve CDSE/provider, collection and external item IDs, acquisition metadata, footprint/bbox, sanitized source metadata, discovery and refresh timestamps. Use idempotent product upserts; keep catalogue discovery records separate from processing jobs and derived assets.
- Satellite footprints are catalogue coverage only. Do not fabricate products, render fake rasters, derive indices, or make claims about groundwater, salinity, EC/TDS, water quality or seawater intrusion from product discovery. Sentinel-1 GRD is SAR; Sentinel-2 L2A is surface reflectance.
- Use bounded timeouts/retries/cache/response sizes and disclose external provider availability. Never tie satellite search polling to IoT telemetry cadence. Read `docs/architecture/satellite-data-architecture.md`, `docs/architecture/copernicus-provider-integration.md`, `docs/api/satellite-catalogue-api.md`, and `docs/development/satellite-discovery-local-testing.md` for the shipped contract.

## Ten-task roadmap

1. **Task 01 – Repository Initialization, Brand Integration, Architecture and Development Environment.** Establish repository structure, protected brand assets, React/Vite and FastAPI foundations, firmware copy and configuration hygiene, and architecture documentation.
2. **Task 02 – Core Backend, PostgreSQL/PostGIS Database and Platform Infrastructure.** Build validated backend modules, database models and migrations, local infrastructure, and a safe path for legacy data migration. Depends on Task 01.
3. **Task 03 – ESP32 IoT Integration, Device Management and Real-Time Telemetry Infrastructure.** Integrate the existing device contract, ingest and validate readings, manage device/boot identity and duplicate handling, and expose telemetry. Depends on Task 02 and the hardware contract.
4. **Task 04 – React Frontend, Premium Design System and Brand Implementation.** Establish accessible reusable UI foundations and brand styling. Depends on Task 01.
5. **Task 05 – Application Dashboard, Authentication, User Management and Live IoT Monitoring.** Add protected workflows and live telemetry views. Depends on Tasks 02–04.
6. **Task 06 – Netravati–Gurupura Study Area, Geospatial Foundation and Interactive GIS Mapping.** Load verified AOI inputs, spatial services, and map foundations. Depends on Tasks 02 and 04.
7. **Task 07 – Copernicus Data Space Integration, Sentinel-1 and Sentinel-2 Satellite Data Discovery.** Discover real products and preserve metadata, using the worker and configured STAC service. Depends on Tasks 02 and 06.
8. **Task 08 – Satellite Image Processing, Environmental Data Integration and Geospatial Indicator Engine.** Process validated products and derive traceable indicators. Depends on Tasks 06–07.
9. **Task 09 – Explainable Vulnerability Assessment, AI-Assisted Analysis and Adaptive Sampling Recommendations.** Implement explainable, qualified assessments and field-verifiable candidate recommendations. Depends on Tasks 03, 05, 06, and 08.
10. **Task 10 – Complete Platform Integration, Professional Geospatial Dashboard, Testing and MVP Release.** Integrate, verify, document, and prepare an MVP release. Depends on Tasks 01–09.

## Raster processing and environmental data (Task 08)

- Processing jobs are persisted in PostgreSQL and claimed by a bounded worker with leases; never process large rasters in API handlers or treat browser polling/WebSockets as durable job state.
- Preserve the exact Task 07 product and AOI/search snapshot as lineage. Require explicit user submission before download. Resolve CDSE OData product identity unambiguously; credentials remain server-side. Never construct a download from untrusted URLs or expose storage paths.
- Keep downloaded archives and output rasters under the private configured storage root. Validate archives, byte limits, checksums, CRS, COG structure and metadata before publication. Serve tiles/downloads only through authenticated bounded APIs.
- Sentinel-2 surface reflectance must use product BOA quantification and per-band offsets; DN=0 remains NoData. Keep MNDWI on a 20 m output grid due to B11 native resolution, SCL nearest-neighbour masked, and retain formula/quality/processing lineage.
- Sentinel-1 must use SNAP GPT processing and calibrated Sigma0 before any dB output. If SNAP is unavailable, block the job; never publish raw GRD DN as calibrated backscatter. Speckle filtering is opt-in.
- CHIRPS retains its 0.05-degree grid and is a satellite/gauge rainfall estimate. Copernicus DEM GLO-90 is a DSM. Imported environmental rasters require source/license/date/CRS/resolution provenance.
- Spectral indices, SAR backscatter, DEM and rainfall are environmental context, not salinity, EC, TDS, intrusion or vulnerability measurements. Do not invent scenes or substitute synthetic rasters in the application.
- See `docs/architecture/raster-processing-architecture.md`, `docs/architecture/environmental-indicator-engine.md`, `docs/satellite/sentinel-1-processing.md`, `docs/satellite/sentinel-2-processing.md`, and `docs/development/raster-processing-local-testing.md`.

## Environmental intelligence and field evidence (Task 09)

- Keep monitoring stations separate from hydrogeological sampling sites. Never assume an IoT station is a well or that a demo device supplies groundwater chemistry.
- Preserve source, units, collection/measurement time, method, qualifiers, detection limits, datum, coordinate verification and review history. Original sensor voltage and original sample records are not overwritten by derived values.
- Manual site coordinates remain unverified until an administrator records source, method, notes, user and UTC verification time. Unknown aquifer properties, well geometry, chemistry and vertical datum stay null.
- Groundwater head can be derived from depth to water only when measuring-point elevation and a declared vertical datum are supplied. DEM elevation is not groundwater head.
- GALDIT has six mandatory factors. Never calculate partial/renormalized scores. A complete rating profile requires geographic scope, factor rating definitions, source, version and administrative review. Administrative approval is not independent scientific validation.
- Keep susceptibility separate from observations, satellite context, sensor readings and network coverage. NDWI/MNDWI/NDVI, SAR response, rainfall, DEM and uncalibrated TDS probe mV are not groundwater salinity evidence.
- Sampling recommendations are proposed survey candidates only. Require explicit validated AOI; use a projected CRS for spacing. Use verified groundwater sites only as coverage evidence. Do not claim land access or existing wells, and do not infer water/land suitability without sourced hydrography/land mask.
- Sensor calibration remains a proposal until reviewed; preserve raw telemetry and reference points. No EC/TDS is derived or applied to historic telemetry by default.
- AI is optional, server-side, and narrative-only. Use Responses API with bounded evidence, structured output and evidence references. Never let a model change deterministic values, invent sources, coordinates, observations, or causal claims. Without credentials, show deterministic readiness and explicit AI-unavailable status.
- Assessment runs and sampling plans preserve input snapshots and versions. Never overwrite old result evidence when new samples arrive. Do not claim an assessment worker is available unless a durable queue handler is registered and verified.
- Readiness includes actual inputs and dependencies. The project currently has no configured official pilot boundary, groundwater lab samples, aquifer parameter layers, sourced shoreline, field-verified well coordinates, approved calibration, or locally approved GALDIT rating profile.
- Read `docs/architecture/environmental-intelligence-architecture.md`, `docs/assessment/`, `docs/environmental-data/`, and `docs/development/task09-local-testing.md` before assessment or sampling work.

## Release integration (Task 10)

- Keep the React app, FastAPI API, PostgreSQL/PostGIS, and database-backed worker as a modular monolith. Keep provider and scientific domains in separate modules; do not add duplicate service frameworks or automatic migration at startup.
- `/health` is liveness. `/ready` checks PostgreSQL/PostGIS. Admin-only `/api/v1/system/status` reports bounded local/optional capabilities without polling CDSE. An active-job heartbeat is not proof of idle worker health; report idle/unverified accurately.
- Dashboard aggregates must come from persisted records and stay bounded. Do not seed environmental content or claim that catalogued products have been processed.
- Compose keeps Postgres off public interfaces and raster files outside the web root. Production requires a trusted HTTPS reverse proxy, secure cookies, external secret injection, restricted DB networking, persistent volumes, and an explicit migration release step.
- Read `docs/deployment/local-deployment.md`, `docs/deployment/database-backup-and-restore.md`, and `docs/scientific/scientific-readiness.md` before setup/release changes. `scripts/preflight.py` is read-only; `scripts/verify_release.py` must not migrate/reset data; archive creation excludes local data, secrets, caches, and dependencies.
- A single Alembic head or passing SQLite/mock tests is not PostGIS verification. Report live migration, browser, provider, physical hardware, and scientific-validation status separately.
- The MVP readiness matrix in `docs/scientific/scientific-readiness.md` is authoritative. GALDIT requires all factors and a reviewed local profile; candidate sites require explicit AOI and physical verification. Make no unsupported salinity, intrusion, prediction, or accuracy claims.
