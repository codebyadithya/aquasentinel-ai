# CHIRPS v3 rainfall

The explicit monthly adapter requests a published CHIRPS v3 global monthly GeoTIFF from the Climate Hazards Center public data host, streams it with a byte cap, validates TIFF signature, EPSG:4326, one band and approximately 0.05-degree grid, computes SHA-256 and stores it privately. A database-backed job is queued only by explicit admin/operator action. It does not automatically download a time series.

Monthly output retains source grid and mm/month metadata. The array helper for sums preserves missing pixels and reports input-period and pixel counts; missing observations are not filled. Do not upsample this coarse grid and present it as fine-scale rainfall. CHIRPS is a satellite/gauge estimate, not an AquaSentinel rain gauge. Daily CHIRPS products are disaggregated from pentad totals; do not interpret their cadence as equivalent to point observations.

Sources: [CHC CHIRPS v3](https://www.chc.ucsb.edu/data/chirps3), [official CHIRPS v3 README](https://data.chc.ucsb.edu/products/CHIRPS/v3.0/README-CHIRPSv3.0.txt). Review the current data citation and terms before redistribution.

Verification on 2026-11-25 retrieved and validated the published `chirps-v3.0.2020.02` GeoTIFF from the official CHC host in an ephemeral Docker container. It was a 21,692,780-byte, single-band Float32 GeoTIFF in EPSG:4326 at 0.05-degree resolution (7200 × 2400; global CHIRPS extent). The file was not retained in the repository or local storage, and no live application database/job was used for that retrieval. Job-to-dataset persistence and dataset discovery are covered by isolated automated tests; a persistent application ingestion has not been performed.
