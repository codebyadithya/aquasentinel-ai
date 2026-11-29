# Copernicus STAC provider integration

The API uses CDSE's public STAC API at `https://stac.dataspace.copernicus.eu/v1/`; the base URL is configurable with `COPERNICUS_STAC_BASE_URL`, HTTPS-only, restricted to approved CDSE catalogue hosts and `/v1/`. No CDSE account or OAuth credential is needed for public metadata search. OAuth, OData fallback, authenticated downloads and Sentinel Hub processing are not implemented.

The live landing response reviewed 2026-11-24 identified catalog `cdse-stac`, reported landing `stac_version` `1.0.0`, advertised GET/POST `/search`, collection links and queryables. The live Sentinel-1 GRD, Sentinel-2 L2A, and Sentinel-2 L1C collection documents were available and each advertised `stac_version` `1.1.0` plus collection queryables. The provider documentation describes its catalogue as STAC 1.1.0. The application stores the version reported by each actual response rather than assuming one version for every resource.

The provider client follows only safe, validated pagination links, handles bounded retries and rate limits, caches metadata/search pages in memory, and limits response and sanitized metadata size. Errors are translated to stable API codes. Provider URLs are never accepted from user input; the UI uses only provider item links that passed host validation.

CDSE says STAC is complementary to OData and has a limited set of collections that evolves. Sentinel-1 GRD and Sentinel-2 L2A are default choices; L1C and other Sentinel collections are discovered dynamically. Collection queryables are the authority for filter visibility and request construction. An OData adapter can be considered later only if a documented discovery gap requires it.
