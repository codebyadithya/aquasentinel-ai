# Environmental intelligence API

All endpoints require a human session; POST/PATCH require the existing CSRF cookie/header. Admin/operator can edit field data and create assessments/plans. Admin-only actions verify site coordinates, review calibration and approve method profiles.

## Field data

- `GET/POST /api/v1/field/sites`; `POST /api/v1/field/sites/{id}/verify-coordinates`
- `GET/POST /api/v1/field/samples`
- `GET/POST /api/v1/field/lab-results`
- `GET/POST /api/v1/field/groundwater-levels`
- `GET /api/v1/field/imports/template`; `POST /api/v1/field/imports/preview`; `POST /api/v1/field/imports/commit`; `GET /api/v1/field/imports`
- `GET/POST /api/v1/calibrations`; `POST /api/v1/calibrations/{id}/review`

Coordinate values are longitude then latitude. Entered coordinates are unverified until an administrator records source, method and notes. To derive water-level elevation, provide depth to water, measuring-point elevation and vertical datum; the API computes elevation = reference elevation − depth. Otherwise elevation stays null.

## Assessments and plans

- `GET /api/v1/assessments/readiness`
- `GET /api/v1/assessments/methods`; admin `POST /api/v1/assessments/methods` and `POST /api/v1/assessments/methods/{id}/approve`
- `POST /api/v1/assessments/runs`; `GET /api/v1/assessments/runs`; `GET /api/v1/assessments/runs/{id}`; `GET /api/v1/assessments/runs/{id}/explanation`; admin/operator `POST /api/v1/assessments/runs/{id}/ai-analysis`
- `POST /api/v1/sampling-plans`; `GET /api/v1/sampling-plans`; `POST /api/v1/sampling-plans/{id}/generate`; `GET /api/v1/sampling-plans/{id}/candidates`; `PATCH /api/v1/sampling-plans/{id}/candidates/{candidate_id}`
- `GET /api/v1/ai/status`

Assessment request example (illustrative geometry only, not an actual pilot AOI): `{"aoi":{"type":"Polygon","coordinates":[[[0,0],[0,1],[1,1],[1,0],[0,0]]]}}`. It will be rejected if unsuitable geographic values/topology are supplied. No AOI is preconfigured. Runs with missing factors are `not_assessable`; otherwise the current unimplemented execution worker is reported `blocked_dependency` without a score.

Sampling-plan candidate creation is explicit; records are not existing sampling sites. Provisional candidate APIs disclose that there is no hydrography/land mask.
