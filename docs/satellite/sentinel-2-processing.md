# Sentinel-2 L2A processing

The worker accepts only selected `sentinel-2-l2a` catalogue products. It resolves and downloads the exact CDSE OData product, validates and safely extracts the archive, requires exactly one `MTD_MSIL2A.xml`, discovers required JP2 assets and reads quantification, per-band offsets and processing baseline from product metadata.

Reflectance uses `(DN + BOA_ADD_OFFSET) / BOA_QUANTIFICATION_VALUE`; zero DN is nodata. AOI selects a UTM zone from its representative point. NDWI and NDVI outputs use a 10 m grid; MNDWI uses 20 m to preserve B11's native information content. Reflectance alignment uses bilinear resampling and SCL uses nearest-neighbour. Pixels outside the saved AOI and SCL classes other than 4/5/6 are masked. Missing bands, metadata, invalid grids, or oversized AOI grids fail the job rather than being silently substituted.

Outputs are float32 continuous dimensionless index COGs with NoData, statistics, valid-pixel coverage, formula, offsets, baseline, input bands, CRS, resolution and source item lineage. The output is surface spectral context; no universal threshold, turbidity, chlorophyll, EC, TDS, salinity or intrusion result is generated.

Actual processing requires CDSE download credentials and an installed Rasterio/GDAL worker environment. No regional scene was available or processed during this task.
