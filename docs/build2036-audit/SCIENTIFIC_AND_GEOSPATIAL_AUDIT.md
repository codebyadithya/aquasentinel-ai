# Scientific and geospatial audit

## Spatial foundations

- PostGIS is the intended store. `MonitoringStation.location`, `StudyArea.geometry`, `SamplingSite.geometry`, candidate points, catalogue footprints and raster footprints use GeoAlchemy geometry with SRID 4326; spatial indexes are declared in models/migrations.
- GeoJSON is treated as longitude/latitude and validated through `apps/api/app/services/geojson_validation.py`; invalid polygon topology is rejected rather than silently fixed. Station and sampling-site locations may be null/unverified.
- Bounding-box station queries in `apps/api/app/api/geospatial.py` use PostGIS predicates; database integration is not established by the SQLite geometry stubs.
- `pyproj` is declared in API/worker manifests, but active-environment preflight detects it absent. Candidate generation explicitly blocks without it. No degree-based metric distances should be used; code uses a projected UTM zone for candidate spacing.
- No operational verified study area or sourced shoreline is configured. `DEFAULT_STUDY_NAME` in `apps/web/src/features/map/geospatial-map-page.tsx` is only a name prefill. The map camera/default viewport is not a saved operational polygon. No `data/aoi` file exists beyond README.

## Measurement and provenance correctness

- `ReadingIn` in `apps/api/app/schemas/iot.py` restricts ADC 0–4095 and voltage 0–3300 mV. A `temperature_valid=true` sample requires a DS18B20-range value; invalid temperature is retained with a quality flag, not promoted as valid.
- `SensorReading` persists sample and server receipt times separately, source classification, calibration status and optional signal. `POST /api/v1/readings` checks token/device/source/station, inserts idempotently by device+boot+sequence, commits before telemetry publish, and sends raw mV unchanged.
- Firmware source confirms GPIO34/GPIO18, ADC_2_5db, median sample collection, Bearer token, approximately three-second acquisition, boot/sequence-preserving bounded queue/retry. The local `secrets.h` exists but was not opened or printed. No physical hardware transaction was run.
- Chemistry values retain source units and original representation; groundwater level stores depth-to-water separately from datum-referenced level elevation. Conversion helper returns no elevation when datum/reference inputs are absent.
- Calibration has draft/review status and points, but no approved calibration. Raw voltage must remain only “TDS probe response (mV)”; it is not EC, TDS ppm, or salinity.

## Satellite/environmental evidence

- `CopernicusStacClient` normalizes real STAC properties/geometry and stores collection and external item identity, search AOI snapshot and ordered items. Filters are constrained to collection queryables. STAC footprint is coverage only, not image pixels.
- Task 08 functions implement offset-aware surface reflectance, NoData and SCL masking, NDWI/MNDWI/NDVI, SNAP Sigma0 graph, CHIRPS monthly metadata checks and raster support. Implemented functions do not prove working end-to-end processing in this current environment.
- Active preflight: Rasterio and GDAL bindings unavailable, SNAP GPT unavailable. The API tile handler imports Rasterio on demand and returns 503 if absent. Worker raster tests fail to collect in this host. The Docker image could not be checked because Docker daemon is unavailable.
- CHIRPS v3 monthly product is coarse (~0.05 degree) rainfall context (mm/month), not local rain gauge/net recharge. A prior task reported August 2020 GeoTIFF ingestion; current DB and current tile render are unverified.
- Copernicus DEM GLO-90 is a DSM and is not groundwater head. No elevation or slope product was established in current DB.
- Sentinel-2 optical indices are surface context; Sentinel-1 backscatter is SAR surface response. Neither directly measures groundwater chemistry/salinity.

## GALDIT and sampling

- `GALDIT_WEIGHTS` in `apps/api/app/services/environmental_intelligence.py` matches the cited reference vector, and `galdit_index` refuses missing factors. However, `/api/v1/assessments/runs` snapshots readiness; it does not submit a GALDIT scoring worker. If all factors/profile were somehow present it still stores blocked status and says no reproducible raster/per-site worker exists. The method endpoint returns `execution_allowed:false` and no rating classes.
- Readiness presently lacks verified local aquifer occurrence, hydraulic conductivity, datum-referenced water levels, verified shoreline, accepted repeated chloride/chemistry and aquifer thickness. No local profile is approved. No score, map, probability or model validation is available.
- Sampling plan requires explicit polygon input or a configured verified study boundary. Candidate points use coverage gaps to verified groundwater-site categories. No local AOI/site observations, `pyproj`, land mask, sourced hydrography or access data were verified. The method doc states candidates may fall on water or inaccessible land.
- Candidates are proposed survey points, not real wells. Distance to the coast alone is not an intrusion score. No spatial interpolation or heatmap is justified by sparse point data.

## Defensible submission outputs

1. Provenance-aware raw IoT telemetry and device health, if the live stack is available.
2. Real Copernicus catalogue metadata and product footprints, clearly distinct from raster processing.
3. Input completeness/data-readiness explanations.
4. Field-data organization and unit/quality metadata.
5. Coverage-gap candidate planning only after explicit AOI and with access/land verification caveats.
6. Actual processed raster layers only when a real persisted asset and functioning authenticated tile path are confirmed.

Not defensible: groundwater salinity predictions, proven seawater intrusion, validated GALDIT score/maps, risk probabilities, unsupported accuracy/confidence, or interpretations based solely on remote-sensing surfaces.
