# Adaptive sampling candidate methodology

Create a plan with an explicit valid EPSG:4326 polygon and provenance description. Candidate generation requires pyproj to project the AOI to its local UTM zone. A hexagonal grid is spaced using the configured minimum distance, candidates are kept inside the AOI, and ranking is descending distance from the nearest verified groundwater well/observation well/piezometer. Existing coordinates are used only when verified. The plan stores the projection, site IDs and ranked criteria.

This is coverage-gap prioritization only; no risk score is produced. No land mask/hydrography is configured, so output can include unsuitable water or inaccessible locations. Every point is a proposed survey candidate, not an existing well. Field access, permissions, safety and actual well suitability require physical verification. Plans store versions and snapshots; regenerating the same plan is not an automatic adaptive update mechanism yet.

Recommended next observations depend on the identified gaps: groundwater head tied to a datum and repeated field/laboratory chemistry with conductivity reference calibration, chloride and relevant major ions. Tide/estuary reference locations remain surface-water sites, never groundwater wells.
