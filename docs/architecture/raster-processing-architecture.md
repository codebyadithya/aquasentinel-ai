# Raster processing architecture

## Flow and trust boundaries

The authenticated API accepts an explicit job request linked to a saved Task 07 search and product. It validates role, product/search association, source footprint intersection, AOI snapshot and area limits, then persists a PostgreSQL job with a stable idempotency key. The API never downloads or processes a scene in a request handler.

The single local worker claims jobs transactionally with `FOR UPDATE SKIP LOCKED`, records a lease/heartbeat and stages downloads under the private storage root. It validates product identity and archive contents, runs a selected processor, writes COG outputs to temporary files, checks their layout, atomically promotes files, and commits raster metadata and job state. PostgreSQL job state is authoritative; WebSockets are not used as a job queue.

```text
CDSE STAC record + saved AOI snapshot
  -> explicit authenticated processing job
  -> PostgreSQL lease queue
  -> worker: OData identity resolution -> streamed archive -> safe extraction
  -> Sentinel processor / environmental adapter -> validated COG
  -> private local storage + RasterAsset lineage
  -> authenticated metadata, download, XYZ tile APIs
```

The local storage backend is replaceable. Browser requests use authenticated same-origin APIs; the filesystem root is never served statically. One worker is the default to bound laptop CPU, RAM, disk and provider use. `SKIP LOCKED` is PostgreSQL behavior and is not established by SQLite tests.

## Provenance and lifecycle

`ProcessingJob` records user, source catalogue product/search or environmental source, AOI snapshot, requested outputs, parameters, status, retry and lease information, timestamps, sanitized errors, warnings and report. `RasterAsset` links a published output to its job and original Task 07 item, with checksum, COG metadata, CRS/resolution, bounds/footprint, statistics, quality, software, parameters and lineage. `EnvironmentalDataset` records sourced external or administrator-imported reference rasters. These are data discovery/processing records, not vulnerability predictions.

The AOI snapshot is retained from the catalogue search; workers do not silently substitute an active study boundary. Temporary or provisional geometry remains labelled as such.

## Raster delivery

Final products are COG candidates built with Rasterio/GDAL COG support and validated by the `LAYOUT=COG` metadata tag and dimensions. Authenticated tile endpoints render XYZ Web Mercator PNGs with nodata transparency; downloads are authenticated. Tile rendering requires the optional Rasterio worker/API environment. Local private storage defaults to `./var/aquasentinel`, ignored by Git.

## Deferred scope

No salinity, EC, TDS, seawater-intrusion or vulnerability estimate is produced. Task 09 owns qualified assessment logic. No real product has yet been downloaded or processed in this development workspace.
