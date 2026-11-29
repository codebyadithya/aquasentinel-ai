# AquaSentinel processing worker

The worker claims durable processing jobs from PostgreSQL and runs selected
satellite and environmental ingestion workflows outside API request handlers.
The Compose image installs the pinned worker package with its declared `raster`
extra (`apps/worker[raster]`). This installs Rasterio plus the worker's pinned
NumPy and pyproj runtime dependencies. Rasterio's bundled GDAL drivers are
checked at worker startup and again before jobs run.

CHIRPS monthly ingestion is explicit by year and month. The worker streams the
official source file into private storage, checks the TIFF signature and size,
validates the EPSG:4326 global 0.05-degree grid and reads a bounded pixel sample.
It then records the GeoTIFF metadata, source/product identifiers, checksum,
period and units in `environmental_datasets` and links the dataset ID in the
processing-job report. The same dataset appears in the authenticated
Environmental Datasets list and can be downloaded or requested through the
existing authenticated raster-tile route when Rasterio is installed in the API
environment. The API's raster extra remains optional and separate from the
worker's processing dependencies.

Build the production worker image with `docker compose build worker`. Run the
isolated worker tests using the Dockerfile's test target:

```powershell
docker build --target test -f apps/worker/Dockerfile -t aquasentinel-worker-test .
docker run --rm --network none aquasentinel-worker-test
```

SNAP GPT remains a separate optional application for Sentinel-1 processing and
is not installed by the worker image.
