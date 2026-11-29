# Satellite catalogue API

Every endpoint requires a human application session. Device Bearer tokens are not accepted. Search uses the authenticated account as its provenance owner. JSON errors use FastAPI's `detail`; provider failures include stable `{code, message}` details.

## Catalogue

- `GET /api/v1/satellite/catalog/status` — live landing-page reachability/version.
- `GET /api/v1/satellite/collections` — live Sentinel-1/2 collection records with each collection's current queryables.
- `GET /api/v1/satellite/collections/{collection_id}` — one discovered collection and queryables.

## Search

`POST /api/v1/satellite/search` accepts an allow-listed collection ID, timezone-aware start/end, limit bounded by `COPERNICUS_SEARCH_MAX_RESULTS`, structured filters, and exactly one area mode:

```json
{
  "collection_ids": ["sentinel-2-l2a"],
  "area_source": "viewport",
  "bbox": [74.7, 12.7, 75.0, 13.0],
  "start": "2026-10-24T00:00:00Z",
  "end": "2026-11-24T23:59:59Z",
  "limit": 20,
  "filters": { "cloud_cover_max": 35 }
}
```

The coordinates above are illustrative schema values, not a configured AOI. `active_study_area` accepts optional `study_area_id` and requires a configured active boundary. `temporary_geojson` accepts a Polygon/MultiPolygon or Task 06-supported Feature/FeatureCollection form under the request-size and vertex limits. It remains a search-only extent. Available filters are validated against queryables of every selected collection. The response includes `discovered_count` (currently loaded catalogue item records; `result_count` is its compatibility alias), `geometry_count` (items with valid persisted provider footprints), and `downloaded_count` (distinct products with a stored processing-job archive). These are distinct from the provider's total matches, which may be unavailable, and from processed raster assets. Product `geometry_status` is `valid`, `missing`, or `invalid`. Invalid/missing geometry never gets inferred from a bbox. The response also includes page, `next_page_available`, provider-reported version and exact search-area geometry/status.

- `GET /api/v1/satellite/searches?limit=20&offset=0` — caller's bounded search history and source snapshots.
- `GET /api/v1/satellite/searches/{search_id}` — first loaded page/result snapshot, caller-owned only.
- `GET /api/v1/satellite/searches/{search_id}/pages/{page}` — sequentially follow stored provider pagination; page range is bounded.
- `GET /api/v1/satellite/products/{collection_id}/{item_id}` — catalog record, or retrieves and stores one item from a dynamically discovered collection.

Product responses keep provider, external item/collection IDs, acquisition timestamp, bbox, footprint, normalized and sanitized metadata, safe item URL, first discovered and last refreshed timestamps. No asset binary is returned. Provider links are restricted to the configured official host.
