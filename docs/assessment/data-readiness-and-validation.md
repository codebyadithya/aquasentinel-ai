# Data readiness and validation

`GET /api/v1/assessments/readiness` reports current database-backed evidence, factor availability and optional processing dependencies. A successful count does not mean spatial coverage, temporal representativeness or scientific confidence. `confidence` is intentionally null.

Current factor requirements: G needs documented aquifer type; A needs sourced aquifer hydraulic conductivity; L needs water-level elevation relative to a declared datum; D needs a sourced, reviewed shoreline; I needs repeated, accepted groundwater chloride chemistry; T needs sourced aquifer thickness. Current readiness filters require provenance/accepted status where available. Exact source quality and geographic coverage still need expert review.

No independent validation samples or validation design are available. Runs are marked `not_independently_validated`. No AUC, accuracy, precision, confidence interval or confidence percentage is fabricated. The application currently records readiness snapshots rather than producing raster/per-site GALDIT results.
