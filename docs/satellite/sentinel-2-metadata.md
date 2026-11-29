# Sentinel-2 catalogue metadata

The Explorer defaults to `sentinel-2-l2a` when available. `sentinel-2-l1c` was present in the live collection list on 2026-11-24. The live `sentinel-2-l2a/queryables` schema checked that day advertised `eo:cloud_cover`, `sat:orbit_state`, `sat:relative_orbit`, `platform`, `product:type`, `processing:version`, `grid:code`, and core item fields. The UI reads each selected collection's queryables and shows cloud-cover filtering only when supported.

Stored metadata includes collection, item ID, platform, instrument, acquisition time/interval, processing level, product type, `eo:cloud_cover` when present, MGRS tile when present, available band descriptions, bbox, footprint, source metadata and the safe provider item URL. Cloud cover is an acquisition-quality descriptor and not a water-quality measurement.

Sentinel-2 L2A is surface reflectance. Task 08 adds offset-aware NDWI/MNDWI/NDVI processing, but no regional product has been processed here. These indices do not infer groundwater salinity or independently establish water quality.
