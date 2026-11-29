# Scientific and operational readiness

| Capability                        | Status                         | Evidence / limitation                                                                                                           |
| --------------------------------- | ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------- |
| IoT firmware/backend              | `implemented`                  | Automated contract and API tests; physical end-to-end check pending.                                                            |
| PostgreSQL/PostGIS                | `not_verified`                 | Compose and migrations exist; offline SQL generation passed through the sole head, but live migration/application not verified. |
| GIS map                           | `implemented`                  | Map code exists; no verified operational study-area boundary is configured.                                                     |
| CDSE catalogue                    | `not_verified`                 | Connectivity was reported verified in Task 07; not repeated in Task 10. No selected regional search AOI.                        |
| Sentinel raster processing        | `dependency_blocked`           | No real regional product processed; Rasterio/GDAL and SNAP are not verified here.                                               |
| Hydrogeological field records     | `data_missing`                 | No verified regional wells, chemistry or groundwater-level series are available.                                                |
| Probe calibration                 | `data_missing`                 | No approved calibration; show only TDS probe response (mV).                                                                     |
| GALDIT                            | `data_missing`                 | Required factors and approved local rating definitions are unavailable; no index generated.                                     |
| Adaptive sampling                 | `dependency_blocked`           | Explicit AOI, projected CRS dependency, sourced land/hydrography and field review required.                                     |
| AI narrative                      | `configuration_required`       | Disabled by default; provider request not tested. Deterministic readiness remains available.                                    |
| Independent scientific validation | `not_scientifically_validated` | No regional ground-truth validation performed.                                                                                  |

This readiness report describes software and evidence availability. It is not a groundwater assessment. Surface indices, SAR backscatter, DEM and gridded rainfall do not measure groundwater salinity. A single chemistry observation does not establish seawater intrusion. Any future screening requires expert-reviewed local hydrogeological data, measurement provenance, adequate spatial/temporal coverage, and independent field validation.
