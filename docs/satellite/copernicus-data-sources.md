# Copernicus Data Space catalogue sources

Primary metadata service: [CDSE STAC documentation](https://documentation.dataspace.copernicus.eu/APIs/STAC.html), endpoint `https://stac.dataspace.copernicus.eu/v1/`. The legacy `https://catalogue.dataspace.copernicus.eu/stac` endpoint is deprecated and is not used. The STAC catalogue is a complementary discovery interface to OData and collection availability can evolve.

Collection definitions reviewed 2026-11-24:

- `sentinel-1-grd` — Sentinel-1 Level-1 GRD, STAC 1.1.0 in the collection document. The provider lists ESA as producer and links the Sentinel data legal notice. Its description states focused, detected, multi-looked data projected to ground range.
- `sentinel-2-l2a` — Sentinel-2 Level-2A surface-reflectance collection, STAC 1.1.0. The provider metadata includes band definitions and a Sentinel data legal notice.
- `sentinel-2-l1c` — Sentinel-2 Level-1C collection, STAC 1.1.0; dynamically shown if present.

The live `/v1/` landing-page response observed in this review reports STAC 1.0.0, while collection documents report 1.1.0 and the current provider documentation describes STAC 1.1.0. These response-level differences are retained rather than normalized into an assumed version.

Catalogue metadata and product discovery are public at the time of implementation. Data use and attribution are governed by the applicable [Copernicus Sentinel data legal notice](https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice). Provider metadata is not a raster download and is not itself an environmental observation. Retain product IDs, collection, acquisition time, source metadata, item link and provider when processing is later introduced.
