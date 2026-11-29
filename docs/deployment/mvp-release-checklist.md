# MVP release checklist

## Implementation audit

- Authentication, user roles, device provisioning, telemetry, catalogue APIs, raster jobs, field records and protected React routes are implemented and have automated tests.
- Compose/PostGIS definitions and Alembic revisions exist; the migration chain emits offline SQL through `20261124_0007`, but no live PostgreSQL/PostGIS migration has been executed in this environment.
- CDSE catalogue access was reported verified during Task 07; no Task 10 live query was repeated. Regional search geometry is not configured.
- Raster workflows and tile endpoints exist. No genuine regional raster product was processed or rendered in this environment; optional native dependencies remain unverified.
- GALDIT readiness and method-profile governance exist; there is no approved local profile or complete execution worker. No score/map is produced.
- Sampling-plan API/UI exists. Candidate generation requires projected-distance support and real AOI; current environment lacks pyproj, and no candidates were generated.
- AI narratives are optional, evidence-scoped and disabled by default; no provider request was made.

## Release gates

- [x] Source package, lockfiles/templates, docs, unit tests, single migration head, offline migration SQL generation and local checks present.
- [ ] Clean PostGIS migration and spatial-query rehearsal.
- [ ] Backup and restore rehearsal including raster storage.
- [ ] Browser visual and authenticated end-to-end review.
- [ ] ESP32 physical end-to-end check against the current backend.
- [ ] Real CDSE product discovery/search in the selected AOI.
- [ ] Real supported raster processing and tile visualization.
- [ ] Local hydrogeological data and expert-approved GALDIT ratings.
- [ ] Calibration approval, field validation, and independent scientific review.
- [x] npm production dependency audit: `npm audit --omit=dev` reported zero vulnerabilities.
- [ ] Python dependency audit: `pip-audit` is unavailable in this environment.
- [ ] Security review is an engineering review against applicable ASVS controls, not a certification.

## Release decision

**Not yet ready** for controlled pilot or production deployment. The source is prepared for local setup and review, but live database migration, recovery, browser, hardware and scientific validation gates remain open. A local technical demonstration can be attempted after the user configures `.env`, starts PostGIS, applies migration `20261124_0007`, and creates an administrator; those live steps were not verified here.
