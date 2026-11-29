# Sentinel-1 catalogue metadata

The Explorer searches Sentinel-1 collections advertised by CDSE, with `sentinel-1-grd` selected as the initial GRD option when available. Other Sentinel-1 products such as SLC are discovered dynamically and remain optional until their collection metadata/queryables are present. In the live `sentinel-1-grd/queryables` schema checked 2026-11-24, the provider advertised `platform`, `product:type`, `sat:orbit_state`, `sar:polarizations`, `sat:relative_orbit`, `sar:instrument_mode`, `datetime` and other core item fields. Filter controls are driven by each live collection's queryables rather than assuming every listed field is supported everywhere.

Stored item metadata includes available platform/instrument, acquisition datetime or interval, processing level, product type, SAR mode/polarizations, orbit state/relative orbit, view/incidence information, bbox, polygon footprint, item identifier and safe provider link. Missing fields remain null or omitted.

GRD is a SAR data product. Catalogue footprints and properties do not represent calibrated backscatter or directly measure salinity, groundwater, conductivity or seawater intrusion. Task 08 adds an optional SNAP GPT calibration workflow; it has not been run against a regional scene in this workspace.
