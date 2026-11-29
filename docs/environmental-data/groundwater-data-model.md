# Groundwater and field-data model

`sampling_sites` is distinct from IoT monitoring stations. Site type identifies groundwater wells, observation wells, piezometers, surface-water, estuary, seawater-reference or other locations. Coordinates are optional, EPSG:4326, and manual entry stays unverified. Coordinate verification stores the source, method, notes, user and UTC time.

Hydrogeological values remain nullable. Hydraulic conductivity and aquifer thickness require a documented source before readiness counts them. The field model stores well depth, screen details, ground elevation and vertical datum independently.

`field_samples` preserve medium, sample time, depth, campaign, collection method, field observations, preservation, laboratory and chain-of-custody details. `laboratory_results` preserve reported and normalized value/unit, detection limit, qualifier, method, laboratory, instrument, uncertainty and source metadata. Missing analytes stay absent. `groundwater_level_observations` retain depth-to-water separately from water-level elevation. Elevation is derived only when depth, measuring-point elevation and datum are all supplied.

Original measurements are not silently recalculated. Use a new result/revision and preserve its source. Water-quality interpretation requires method and unit review; a single chloride result is not proof of active seawater intrusion.
