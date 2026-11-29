# Field sampling protocol and imports

Record a unique sample identifier, actual site and medium, UTC collection time, depth where relevant, collection/preservation method, campaign, instrument, sampler, laboratory and chain-of-custody. Record pH and field electrical conductivity with calibration/reference-instrument metadata. Laboratory results should include method, units, detection limit and qualifier. Retain original reported values and units.

The application currently supports manual sampling-site, field-sample, laboratory-result and groundwater-level entry through authenticated `/api/v1/field/*` endpoints. The lab-results CSV template is downloadable; preview stores row-level validation issues, and commit is explicit and idempotent for identical existing result tuples. Preview accepts UTF-8 CSV with a 15 KB request limit and up to 500 rows.

Do not treat TDS-board mV as calibrated conductivity. The current API does not implement a full chain-of-custody workflow, signed record correction or arbitrary analyte-unit conversion. Importers preserve user-supplied units; incompatible chemistry must not be combined without a documented conversion.

Suggested quality review: confirm sample/site medium compatibility, timestamps and timezone; inspect duplicates, units, method, detection qualifiers, laboratory and location verification; flag rather than discard unusual values.
