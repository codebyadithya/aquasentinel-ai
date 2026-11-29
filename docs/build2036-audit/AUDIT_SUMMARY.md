# AquaSentinel AI — BUILD 2036 forensic audit

**Audit date:** 29 November 2026\
**Submission deadline supplied:** 30 November 2026\
**Scope:** source, configuration, docs, existing tests, and safe local diagnostics. No application source, secrets, environment file, database, or migrations were changed.

## Executive finding

AquaSentinel is a substantial modular-monolith codebase for **coastal groundwater evidence organization and field-sampling planning**. It has a real React/FastAPI/PostgreSQL/PostGIS architecture, device-token telemetry, catalogue search, raster/field-data scaffolding, and careful scientific guardrails. It is not a validated groundwater-salinity or seawater-intrusion prediction system.

The strongest submission story is the evidence workflow and transparent readiness: retain IoT measurements with source and units, discover real Copernicus catalogue items, organize field and laboratory evidence, expose missing inputs, and propose survey candidates only when an explicit AOI and runtime dependencies are available. The repository supports this story in code, but the current audit environment cannot demonstrate the whole flow end to end.

## Final recommendation

**B. Submit a focused AquaSentinel after a small number of fixes.** Keep the scope narrow and explain what is demonstrated versus what remains a framework. Do not add a model, claim prediction, or attempt broad refactoring one day before the deadline.

| Score                                     | Assessment |
| ----------------------------------------- | ---------: |
| Technical readiness                       | **67/100** |
| BUILD 2036 submission readiness           | **49/100** |
| Expected after the selected P0/P1 actions | **69/100** |

These are this audit's judgement scores, not official judging weights. The gap is chiefly live demonstration readiness and scientific input availability, not lack of code.

## Current evidence and limits

- React/Vite frontend: 13 test files, **40 tests passed**; TypeScript, ESLint, formatting, and production build passed on this audit. Build still warns that the MapLibre bundle exceeds 500 kB.
- API: **91 passed, 1 skipped** using the repository's in-memory SQLite/geometry stubs. These are not PostGIS tests. The Python executable actually resolves to a sibling AquaSentinel project virtual environment, which contaminates environment-level confidence.
- Worker: the independent SNAP graph tests passed (**3 passed**). The whole worker suite could not collect two raster tests because Rasterio is absent.
- Alembic reports one repository head, `20261124_0007`. No live migration was applied or tested.
- Read-only preflight cannot connect to PostgreSQL/PostGIS; Docker CLI exists but the Docker daemon is unavailable. `pyproj`, Rasterio/GDAL bindings, and SNAP GPT are unavailable in the active Python environment. CDSE download credentials are not configured; `AI_PROVIDER=none`.
- No verified operational AOI, local groundwater chemistry/level dataset, approved calibration, approved local GALDIT ratings, or independent field validation was established by this audit.
- A previous task record reported a real Sentinel-2 catalogue search and a CHIRPS v3 August 2020 ingestion. The current database could not be inspected, so current persisted records and rendered tiles are **not verified by this audit**.
- The folder has no `.git` metadata. `.env` and firmware `secrets.h` exist locally and are ignored by the repository rules; because Git metadata is absent, whether either was ever tracked cannot be established here. Never include them in public materials.

## Top risks

1. No connected PostgreSQL/PostGIS service means no authenticated application session, current user data inspection, or full live demo was confirmed.
2. A filename/README/home-page headline still says “Intrusion Vulnerability Assessment” while no eligible local assessment score or completed GALDIT worker exists.
3. Sampling generation currently cannot run in this host environment (`pyproj` missing); it also has no sourced land mask, so candidates require physical suitability review.
4. Raster visualization through the API depends on Rasterio; that dependency is unavailable here even though worker Docker configuration declares a raster extra.
5. A real sensor calibration, regional field dataset, and independent scientific validation are absent; no salinity or intrusion claim is defensible.

## Five immediate actions

1. Use a clean, project-local Python environment from the repository's pinned manifests; do not use the sibling-project interpreter. Verify imports and preflight.
2. Start the existing local PostGIS service, verify current migration state, and demonstrate a login without applying migrations to an unknown database. If a database is not disposable, do not reset it.
3. Rehearse a short, evidence-first UI flow with data that is actually present. Label `demo_sample`, temporary AOI, catalogue footprints, and unverified candidates on screen and verbally.
4. Use the narrower submission title/value proposition in spoken presentation material; avoid making new source edits unless needed to correct an actually displayed misleading claim.
5. Package only after checking local credentials, firmware secrets, database files, and generated rasters are excluded; submit an archive rather than this non-Git workspace until provenance/working-tree status is resolved.

## Five subsystems to freeze

- Alembic history and database architecture.
- Device payload, token, and telemetry ingestion contract.
- Human authentication and role enforcement.
- Copernicus STAC and raster processing architecture.
- ESP32 hardware/firmware behavior and MapLibre worker/lifecycle implementation.

Critical fixes remain limited to clean-environment/runtime verification and correcting submission claims. Do not change schema or core contracts now.

## Best achievable demonstration

After dependencies and database are made available in the intended local environment:

1. Sign in to the existing application and show actual overview counts, including zero/empty values honestly.
2. Show Live Monitoring only if persisted readings exist; distinguish `demo_sample` from field samples and label the electrical sensor as raw `TDS probe response (mV)`.
3. Use a temporary map viewport or explicitly selected temporary search geometry, state that it is not an operational study-area boundary, and perform a bounded live Copernicus catalogue search. Show actual items/footprints only.
4. Open Environmental Intelligence readiness and show why GALDIT is `not_assessable`; do not submit or imply a score.
5. Show the Sampling Planner only if candidate generation succeeds with a valid explicitly selected AOI and `pyproj`. Label results as survey proposals and show the absence of a land mask/access validation. Otherwise show its blocked state as an honest roadmap boundary, not a fabricated map.

The minimum stable product story is **catalogue discovery + evidence readiness + field follow-up planning**, not satellite-derived groundwater diagnosis. Environmental Layers should be omitted if the authenticated raster tile API cannot read the stored raster.

## Submission items not found in this repository

- BUILD 2036-specific pitch deck/abstract and final application form contents.
- A prepared, timed demo script/video or authenticated browser screenshots.
- A claim-evidence sheet with the exact live data and source attribution used in the demo.
- A clean-machine installation record and a database backup/restore rehearsal.
- A field-validation or calibration report. These cannot be invented and should be described as future work.

No official judging weights were located in this source audit; the score above is an internal engineering/product readiness estimate only.
