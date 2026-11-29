from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime, timedelta

from app.services.copernicus_stac import CopernicusStacClient, StacProviderError


def main() -> None:
    parser = argparse.ArgumentParser(description="Check public CDSE STAC catalogue metadata; no credentials or downloads are used.")
    parser.add_argument("--bbox", help="Optional explicit temporary WGS 84 bbox: west,south,east,north. No default AOI is assumed.")
    parser.add_argument("--days", type=int, default=7, help="Search interval days when --bbox is supplied (1..31).")
    args = parser.parse_args()
    client = CopernicusStacClient()
    try:
        landing = client.landing_page()
        collection_list = client.collections()
        by_id = {item.get("id"): item for item in collection_list if isinstance(item, dict)}
        checks = {}
        for collection_id in ("sentinel-1-grd", "sentinel-2-l2a"):
            collection = by_id.get(collection_id)
            if collection is None:
                checks[collection_id] = {"available": False}
                continue
            queryables = client.queryables(collection_id)
            checks[collection_id] = {
                "available": True,
                "title": collection.get("title"),
                "collection_stac_version": collection.get("stac_version"),
                "queryable_fields": sorted((queryables.get("properties") or {}).keys()),
            }
        result: dict = {"provider": "CDSE", "endpoint_host": "stac.dataspace.copernicus.eu", "landing_stac_version": landing.get("stac_version"), "collections": checks, "spatial_search": "not run; provide an explicit temporary --bbox to perform one"}
        if args.bbox:
            values = [float(value.strip()) for value in args.bbox.split(",")]
            if len(values) != 4 or not (-180 <= values[0] < values[2] <= 180 and -90 <= values[1] < values[3] <= 90):
                raise SystemExit("--bbox must be valid west,south,east,north coordinates in EPSG:4326")
            if not 1 <= args.days <= 31:
                raise SystemExit("--days must be between 1 and 31")
            available = [name for name, entry in checks.items() if entry["available"]]
            if not available:
                raise SystemExit("Neither required Sentinel collection is available")
            end = datetime.now(UTC)
            collection_id = "sentinel-2-l2a" if "sentinel-2-l2a" in available else available[0]
            page = client.search({"collections": [collection_id], "bbox": values, "datetime": f"{(end - timedelta(days=args.days)).isoformat()}/{end.isoformat()}", "limit": 1})
            result["spatial_search"] = {"collection": collection_id, "bbox": values, "days": args.days, "items_returned": len(page.items), "has_next_page": page.next_link is not None}
        print(json.dumps(result, indent=2))
    except StacProviderError as exc:
        raise SystemExit(f"CDSE check failed ({exc.code}): {exc}") from exc
    finally:
        client.close()


if __name__ == "__main__":
    main()
