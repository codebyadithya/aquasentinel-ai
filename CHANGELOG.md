# Changelog

All notable project changes are recorded here.

## Unreleased — Task 10 MVP integration

- Added local Compose API, worker and static web services with persistent database/raster volumes, a production network override, explicit migration guidance and health checks.
- Added an admin-only system capability report, cross-module operational dashboard aggregates, read-only environment preflight, release verification, backup/restore utilities, and a reproducible source ZIP/checksum script.
- Added Task 10 architecture, deployment, recovery, scientific-readiness and field-validation documentation.
- Added `pyproj` to the pinned API dependency set, pinned Ruff in development dependencies, and added focused SNAP graph worker tests.
- Live PostgreSQL/PostGIS, authenticated browser, physical ESP32, regional satellite/raster, and scientific-validation checks remain pending; see the release checklist.

## Unreleased — Task 08

- Added durable raster-processing jobs and raster/environmental dataset catalogues with Alembic revision `20261124_0006`.
- Added private storage, authenticated tile/download APIs, a protected environmental layers workspace, Sentinel-2 L2A indicator processing, SNAP GPT Sentinel-1 workflow, CHIRPS v3 monthly ingestion and sourced GeoTIFF import.
- Added isolated numerical, archive-safety and provider-client tests. No external scene or raster was downloaded or processed in this environment.

## [0.1.0] - 2026-11-23

### Added

- Initial monorepo, frontend and API foundations, firmware configuration template, protected branding copies, and engineering documentation.
