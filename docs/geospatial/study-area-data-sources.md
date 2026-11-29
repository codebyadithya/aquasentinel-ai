# Study-area boundary sources and status

**Status as of 2026-11-23: no operational study-area polygon is configured.** No downloaded or digitised boundary is included in the repository or database.

The target operational study region is the Netravati–Gurupura estuarine/coastal freshwater region in Dakshina Kannada. This operational area is not synonymous with the complete catchment of either river or a formally delineated hydrological basin.

## Source investigation

| Source                                                                                                                                                               | What it provides                                                                        | Assessment for this platform                                                                                                                                                                                                                                    | Accessed   |
| -------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- |
| [Karnataka Water Resources Information System (KWRIS)](https://kwris.aciwrm.org/DistrictDashboard.aspx), Government of Karnataka Water Resources Department / ACIWRM | Interactive administration and hydro-boundary layers, including river basins and rivers | Relevant official discovery portal. The accessible page did not expose a downloadable estuary/coastal operational boundary with verifiable licence and source metadata. Do not trace its display into production geometry.                                      | 2026-11-23 |
| [Karnataka State GIS Portal](https://stategisportal.nic.in/stategisportal/Home/State/29), Government of India                                                        | State-level GIS discovery                                                               | General portal; no specific downloadable Netravati–Gurupura estuary boundary was verified in this task.                                                                                                                                                         | 2026-11-23 |
| [NCESS Annual Report 2018–19](https://www.ncess.gov.in/images/annual-report/NCESS_Annual_Report_2018-19_Eng.pdf)                                                     | Descriptive estuary context and a map titled for the Netravati River basin              | Useful contextual reference; the basin figure is not a downloadable boundary for the operational estuary and may depict a different hydrological extent. It also reports Mangaluru around 12.87°N, 74.88°E, used only for the approximate initial map viewport. | 2026-11-23 |
| [J. Earth System Science study of the Gurupura catchment](https://idr.nitk.ac.in/server/api/core/bitstreams/5ebe4953-37c1-4ac1-ab62-cbddbd3077f9/content)            | Scientific description and figure for a catchment-scale study                           | The catchment boundary is not the operational estuarine/coastal study area. A published figure is not accepted as a GIS boundary.                                                                                                                               | 2026-11-23 |
| [2024 Gurupura River Estuary sampling-map article](https://bpasjournals.com/geology/index.php/journal/article/download/3/138/249)                                    | Published sampling map and study context                                                | The map image is a reference illustration; no underlying downloadable boundary dataset or reusable boundary licence was verified. It is not digitised in this repository.                                                                                       | 2026-11-23 |

The sources help establish regional context, but none provided an accessible, sufficiently documented GIS boundary for the precise operational area. No polygon is loaded, derived from a screenshot, or represented as verified.

## Map camera location

The default MapLibre camera uses approximately longitude 74.88, latitude 12.87, based on the NCESS report's Mangaluru location. It is only a navigational starting view. It is not a station, field observation, AOI vertex, or scientific boundary.

## Basemap provider

The development style is [OpenFreeMap Liberty](https://tiles.openfreemap.org/styles/liberty). OpenFreeMap publishes the public service as as-is with no availability SLA and requires attribution; MapLibre displays style/source attribution in its control. The underlying map data is OpenStreetMap and must retain attribution. See [OpenFreeMap terms](https://openfreemap.org/tos/) and [attribution guidance](https://openfreemap.org/). This basemap is cartographic context only; its river/coastline labels are not validated hydrological data.

## Future boundary acceptance

Before importing a candidate source, record the original dataset identifier, publisher, direct URL, access date, licence or restrictions, CRS, and any transformation/digitisation. Confirm it describes the operational estuarine/coastal area rather than a full basin. A manually digitised line must remain provisional and document its reference map, scale, digitisation method, and uncertainty. Verification requires a separate review and stored method. Keep the no-boundary state until these requirements are met.
