# Raster processing API

All endpoints use the existing human HTTP-only session and same-origin `/api` proxy. Mutating operations require CSRF. Admin/operator can submit/cancel jobs; viewer roles can inspect jobs and published assets under existing ownership rules.

| Method and path                                                      | Purpose                                                                                                                                                        |
| -------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /api/v1/indicators`                                             | Indicator definitions and scientific limitations.                                                                                                              |
| `POST /api/v1/processing/jobs`                                       | Queue selected product outputs from a successful saved Task 07 search; body has `product_id`, `search_id`, `requested_outputs`, optional bounded `parameters`. |
| `GET /api/v1/processing/jobs?limit=&offset=`                         | List authorized durable jobs.                                                                                                                                  |
| `GET /api/v1/processing/jobs/{id}`                                   | Read job state/report.                                                                                                                                         |
| `POST /api/v1/processing/jobs/{id}/cancel`                           | Request cancellation at stage boundaries.                                                                                                                      |
| `GET /api/v1/rasters?product_id=&limit=&offset=`                     | Published raster metadata.                                                                                                                                     |
| `GET /api/v1/rasters/{id}`                                           | Raster metadata and provenance.                                                                                                                                |
| `GET /api/v1/rasters/{id}/download`                                  | Authenticated COG download.                                                                                                                                    |
| `GET /api/v1/rasters/{id}/tiles/{z}/{x}/{y}?band=&minimum=&maximum=` | Authenticated XYZ PNG tile.                                                                                                                                    |
| `GET /api/v1/environmental-datasets/sources`                         | Describes adapters and source status (not availability of a local dataset).                                                                                    |
| `GET /api/v1/environmental-datasets`                                 | Locally ingested/imported dataset metadata.                                                                                                                    |
| `POST /api/v1/environmental-datasets/chirps/monthly`                 | Queue one explicit CHIRPS month, admin/operator.                                                                                                               |
| `POST /api/v1/environmental-datasets/import?...`                     | Admin-only raw GeoTIFF upload with source provenance query metadata. Body is TIFF bytes, not multipart.                                                        |
| `GET /api/v1/environmental-datasets/{id}/download`                   | Authenticated dataset download.                                                                                                                                |
| `GET /api/v1/environmental-datasets/{id}/tiles/{z}/{x}/{y}`          | Authenticated XYZ PNG tile.                                                                                                                                    |

Unavailable raster dependencies return 503 for tile or import operations. Job records expose sanitized errors only; credentials, storage paths and download tokens are not returned.
