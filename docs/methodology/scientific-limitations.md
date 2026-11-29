# Scientific limitations and data language

## Observations and inference

- Satellite instruments observe surface reflectance, backscatter, temperature, or related properties at the sensor's spatial and temporal resolution. They do not directly measure underground groundwater salinity.
- The current TDS module is uncalibrated. Its output in millivolts is not calibrated electrical conductivity (EC), and no verified TDS concentration should be inferred from it.
- EC/TDS is influenced by dissolved ions from multiple sources and does not uniquely identify seawater intrusion.
- Environmental indicators and spatial associations do not automatically constitute validated predictions or causal evidence. Record method, input data, assumptions, uncertainty, and validation status for derived results.
- Sampling recommendations are candidate locations for review and field verification, not confirmed risk points.
- `demo_sample` IoT messages are prototype demonstrations, not regional measurements. Do not attach invented station coordinates or portray them as field data.

## Required presentation distinctions

Label and preserve separate categories for directly measured observations, processed/derived indicators, exploratory assessments, and recommendations. Preserve source, units, timestamp, quality flags, and processing provenance. Clearly state when calibration, validation, spatial coverage, or field confirmation is missing.
