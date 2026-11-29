# Environmental intelligence architecture

Task 09 adds field evidence and decision-support records to the existing modular monolith. Field sites, field samples, laboratory results, groundwater levels and sensor-calibration proposals are relational records with source, time, units and review status. Assessment method profiles and immutable run snapshots are separate from the Task 08 raster/product catalogue. Sampling plans are versioned records containing the submitted AOI, evidence snapshot and candidate records. AI narratives are stored separately from deterministic results.

Human sessions remain the authorization boundary. Admins/operators can enter field evidence and create plans; viewers can inspect it. Admin review is required for coordinate verification, calibration review and method-profile approval. Device-token ingestion remains independent.

Assessment readiness enumerates actual database counts and processing dependency detection. GALDIT requires its six factors (G/A/L/D/I/T), a reviewed method profile and traceable, compatible sources. The current code does not interpolate sparse points, synthesize rasters, or calculate a regional continuous surface. The Postgres-backed worker queue from Task 08 is not yet extended to run GALDIT jobs; an otherwise eligible request is recorded as blocked until a real execution worker exists.

Sampling generation requires an explicit validated WGS84 polygon. `pyproj` chooses a local UTM zone for grid spacing. Candidates are ranked by coverage distance to verified groundwater sampling sites only. No authoritative shoreline/land mask is configured, so candidates cannot be screened against ocean/river areas and always require field verification.

## Current readiness audit

The repository has no configured operational boundary, no field sampling sites or chemistry records, no groundwater-level observations, no approved sensor calibration, no imported hydrogeological datasets, no confirmed processed raster asset and no verified coastline. Rasterio, pyproj and SNAP GPT are unavailable in the audited local Python environment. Code presence in Task 08 is not considered a live processed observation.
