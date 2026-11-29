# Environmental indicator engine

Indicator metadata is defined independently of the UI in `apps/api/app/services/indicator_catalog.py`; numerical functions are in `apps/worker/worker/indicators.py`. Definitions describe formula, required bands, units, resolution and limitations. Outputs persist exact inputs, formulas, processing baseline, offsets, grid, masking and software lineage.

## Sentinel-2 L2A

- NDWI: `(B03 - B08) / (B03 + B08)`, 10 m output grid.
- MNDWI: `(B03 - B11) / (B03 + B11)`, 20 m output grid because B11 is natively 20 m.
- NDVI: `(B08 - B04) / (B08 + B04)`, 10 m output grid.

The processor reads product XML quantification value and per-band BOA offsets: `(DN + BOA_ADD_OFFSET) / QUANTIFICATION_VALUE`; DN=0 is nodata. SCL retains classes 4, 5 and 6 for vegetation, bare ground and water and excludes other classes. SCL is nearest-neighbour aligned; reflectance uses bilinear alignment. These are continuous dimensionless surface spectral indicators. They are not water-quality measurements or salinity evidence. Threshold classification is not enabled by default.

## Sentinel-1

SNAP GPT graph applies orbit correction, thermal noise removal, GRD border-noise removal, Sigma0 calibration and terrain correction using the named Copernicus 90 m DEM. Speckle filtering is opt-in. Sigma0 is converted from linear power to dB only for finite positive pixels. This describes radar backscatter, not salinity.

## Contextual datasets

Copernicus DEM GLO-90 is offered for provenance-validated GeoTIFF import; it is a DSM, and this task does not automatically acquire it or publish slope from a real DEM. CHIRPS v3 monthly ingestion preserves the 0.05-degree EPSG:4326 native grid and mm/month units. It is satellite/gauge-estimated rainfall, not AquaSentinel point telemetry. Array helpers support slope, rainfall sums and compatible pixel-wise temporal medians; they do not fabricate observations. The median helper refuses mismatched baselines/resolutions and preserves the valid-observation count. A complete user-facing multi-scene composite job is not enabled.
