from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from geoalchemy2.elements import WKTElement
from shapely.geometry import box
from sqlalchemy import and_, case, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.api.dependencies import SessionDep, require_roles
from app.core.config import settings
from app.models import ProcessingJob, SatelliteCatalogItem, SatelliteCatalogSearch, SatelliteCatalogSearchResult, StudyArea, User
from app.schemas.satellite import SatelliteProduct, SatelliteSearchIn, SatelliteSearchOut
from app.services.copernicus_stac import (
    MAX_ITEM_JSON_BYTES,
    MAX_PAGES,
    CopernicusStacClient,
    StacProviderError,
    client as stac_client,
    normalize_item,
    validate_provider_link,
)
from app.services.geojson_validation import validate_study_area_geojson

router = APIRouter(prefix="/api/v1/satellite", tags=["satellite catalogue"])
AppUserDep = Annotated[User | None, Depends(require_roles("admin", "operator", "viewer"))]


def _require_user(user: AppUserDep) -> User:
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Human application session required")
    return user


ReaderDep = Annotated[User, Depends(_require_user)]


def _error(error: StacProviderError) -> HTTPException:
    return HTTPException(status_code=error.status_code, detail={"code": error.code, "message": str(error)})


def _available_collection_ids(client: CopernicusStacClient) -> set[str]:
    try:
        collection_list = client.collections()
    except StacProviderError:
        raise
    # The UI is discovery-driven. Search only Sentinel collections returned
    # by the configured official catalogue; no speculative IDs are accepted.
    return {
        str(item.get("id"))
        for item in collection_list
        if isinstance(item, dict)
        and isinstance(item.get("id"), str)
        and item["id"].startswith(("sentinel-1-", "sentinel-2-"))
    }


def _queryable_names(queryables: dict[str, Any]) -> set[str]:
    properties = queryables.get("properties", {})
    return set(properties) if isinstance(properties, dict) else set()


def _area(session: Session, payload: SatelliteSearchIn) -> tuple[dict[str, Any], dict[str, Any], str | None]:
    if payload.area_source == "active_study_area":
        query = select(StudyArea, func.ST_AsGeoJSON(StudyArea.geometry).label("geometry_json")).where(
            StudyArea.is_active.is_(True)
        )
        if payload.study_area_id:
            query = query.where(StudyArea.id == payload.study_area_id)
        row = session.execute(query).one_or_none()
        if row is None:
            raise HTTPException(status_code=409, detail={"code": "study_area_unavailable", "message": "No selected active study-area boundary is configured"})
        area, geometry_json = row
        return json.loads(geometry_json), {"study_area_id": str(area.id), "slug": area.slug, "verification_status": area.verification_status, "geometry": json.loads(geometry_json)}, area.verification_status
    if payload.area_source == "viewport":
        west, south, east, north = payload.bbox or []
        return box(west, south, east, north).__geo_interface__, {"bbox": payload.bbox, "crs": "EPSG:4326"}, "temporary_viewport"
    geometry = validate_study_area_geojson(payload.geometry or {})
    return geometry.__geo_interface__, {"geometry": geometry.__geo_interface__, "crs": "EPSG:4326"}, "temporary_geometry"


def _bbox_envelope_km2(geometry) -> float:
    west, south, east, north = geometry.bounds
    # Spherical rectangular-envelope estimate is intentionally conservative.
    import math

    radius_km = 6371.0088
    width = radius_km * math.radians(east - west) * math.cos(math.radians((north + south) / 2))
    height = radius_km * math.radians(north - south)
    return abs(width * height)


def _provider_body(payload: SatelliteSearchIn, geometry: dict[str, Any], queryable_sets: dict[str, set[str]]) -> dict[str, Any]:
    query: dict[str, Any] = {}
    filter_values = payload.filters
    property_candidates = {
        "cloud_cover_max": ("eo:cloud_cover", {"lte": filter_values.get("cloud_cover_max")}),
        "instrument_mode": ("sar:instrument_mode", {"eq": filter_values.get("instrument_mode")}),
        "orbit_direction": ("sat:orbit_state", {"eq": filter_values.get("orbit_direction")}),
        "product_type": ("product:type", {"eq": filter_values.get("product_type")}),
        "polarization": ("sar:polarizations", {"eq": filter_values.get("polarization", "").split(",")}),
        "platform": ("platform", {"eq": filter_values.get("platform")}),
    }
    allowed_names = set.intersection(*queryable_sets.values()) if queryable_sets else set()
    for input_name, (stac_name, predicate) in property_candidates.items():
        value = filter_values.get(input_name)
        if value is None:
            continue
        if stac_name not in allowed_names:
            raise HTTPException(status_code=422, detail=f"Filter '{input_name}' is not supported by every selected collection")
        if input_name == "cloud_cover_max" and not 0 <= value <= 100:
            raise HTTPException(status_code=422, detail="Cloud cover must be between 0 and 100 percent")
        query[stac_name] = predicate

    body: dict[str, Any] = {
        "collections": payload.collection_ids,
        "datetime": f"{payload.start.astimezone(UTC).isoformat().replace('+00:00', 'Z')}/{payload.end.astimezone(UTC).isoformat().replace('+00:00', 'Z')}",
        "limit": payload.limit,
        "sortby": [{"field": "properties.datetime", "direction": "desc"}],
    }
    if payload.area_source == "viewport":
        body["bbox"] = payload.bbox
    else:
        body["intersects"] = geometry
    if query:
        body["query"] = query
    return body


def _store_product(session: Session, product: dict[str, Any]) -> SatelliteCatalogItem:
    if not product["external_item_id"] or len(product["external_item_id"]) > 500:
        raise StacProviderError("provider_invalid_item", "Catalogue item omitted a valid item identifier", 502)
    safe_url = product.get("item_url")
    if safe_url:
        safe_url = validate_provider_link(safe_url)
    geometry_value = product.get("geometry")
    geometry_wkt = None
    if geometry_value:
        try:
            parsed = validate_study_area_geojson(geometry_value)
        except HTTPException as exc:
            raise StacProviderError("provider_invalid_item_geometry", "Catalogue item returned an invalid footprint", 502) from exc
        geometry_wkt = WKTElement(parsed.wkt, srid=4326)
    serialized = json.dumps(product["source_metadata"], separators=(",", ":"), ensure_ascii=False)
    if len(serialized.encode("utf-8")) > MAX_ITEM_JSON_BYTES:
        raise StacProviderError("provider_item_too_large", "Catalogue item metadata exceeded the storage bound", 502)
    timestamp = datetime.now(UTC)
    acquired_at = product.get("acquired_at")
    if acquired_at:
        try:
            acquired_at = datetime.fromisoformat(acquired_at.replace("Z", "+00:00"))
            if acquired_at.tzinfo is None:
                acquired_at = acquired_at.replace(tzinfo=UTC)
        except (ValueError, AttributeError):
            acquired_at = None
    values = {
        "title": str(product["title"])[:500] if product.get("title") is not None else None,
        "acquired_at": acquired_at,
        "footprint": geometry_wkt,
        "bbox": product.get("bbox"),
        "platform": str(product["platform"])[:120] if product.get("platform") else None,
        "product_type": str(product["product_type"])[:120] if product.get("product_type") else None,
        "cloud_cover": product.get("cloud_cover") if isinstance(product.get("cloud_cover"), (int, float)) and not isinstance(product.get("cloud_cover"), bool) and 0 <= product.get("cloud_cover") <= 100 else None,
        "normalized_metadata": product["normalized_metadata"],
        "source_metadata": product["source_metadata"],
        "item_url": safe_url,
        "last_refreshed_at": timestamp,
    }
    if session.bind and session.bind.dialect.name == "postgresql":
        statement = pg_insert(SatelliteCatalogItem).values(
            provider="cdse-stac", collection_id=product["collection_id"], external_item_id=product["external_item_id"], first_discovered_at=timestamp, **values
        )
        statement = statement.on_conflict_do_update(
            constraint="uq_satellite_product_provider_collection_item",
            set_={key: value for key, value in values.items()},
        ).returning(SatelliteCatalogItem.id)
        product_id = session.scalar(statement)
        return session.get(SatelliteCatalogItem, product_id)

    row = session.scalar(
        select(SatelliteCatalogItem).where(
            SatelliteCatalogItem.provider == "cdse-stac",
            SatelliteCatalogItem.collection_id == product["collection_id"],
            SatelliteCatalogItem.external_item_id == product["external_item_id"],
        )
    )
    if row is None:
        row = SatelliteCatalogItem(provider="cdse-stac", collection_id=product["collection_id"], external_item_id=product["external_item_id"], first_discovered_at=timestamp, **values)
        session.add(row)
        session.flush()
    else:
        for key, value in values.items():
            setattr(row, key, value)
    return row


def _product_out(session: Session, row: SatelliteCatalogItem) -> dict[str, Any]:
    geometry = None
    if row.footprint is not None:
        value = session.scalar(select(func.ST_AsGeoJSON(row.footprint)))
        geometry = json.loads(value) if value else None
    return SatelliteProduct(
        id=row.id,
        provider=row.provider,
        external_item_id=row.external_item_id,
        collection_id=row.collection_id,
        title=row.title,
        acquired_at=row.acquired_at,
        geometry=geometry,
        geometry_status=(
            row.normalized_metadata.get("footprint_status")
            if row.normalized_metadata.get("footprint_status") in {"valid", "missing", "invalid"}
            else ("valid" if geometry is not None else "missing")
        ),
        bbox=row.bbox,
        platform=row.platform,
        product_type=row.product_type,
        cloud_cover=row.cloud_cover,
        item_url=row.item_url,
        normalized_metadata=row.normalized_metadata,
        source_metadata=row.source_metadata,
        first_discovered_at=row.first_discovered_at,
        last_refreshed_at=row.last_refreshed_at,
    ).model_dump()


@router.get("/catalog/status")
def catalogue_status(_: ReaderDep):
    try:
        landing = stac_client.landing_page()
        return {"available": True, "provider": "Copernicus Data Space Ecosystem", "endpoint": settings.copernicus_stac_base_url, "stac_version": landing.get("stac_version"), "catalogue_id": landing.get("id")}
    except StacProviderError as exc:
        raise _error(exc) from exc


@router.get("/collections")
def list_collections(_: ReaderDep, client: CopernicusStacClient = Depends(lambda: stac_client)):
    try:
        result = []
        for item in client.collections():
            collection_id = item.get("id") if isinstance(item, dict) else None
            if not isinstance(collection_id, str) or not collection_id.startswith(("sentinel-1-", "sentinel-2-")):
                continue
            result.append({"id": collection_id, "title": item.get("title"), "description": item.get("description"), "license": item.get("license"), "extent": item.get("extent"), "summaries": item.get("summaries", {}), "stac_version": item.get("stac_version")})
        return result
    except StacProviderError as exc:
        raise _error(exc) from exc


@router.get("/collections/{collection_id}")
def get_collection(collection_id: str, _: ReaderDep, client: CopernicusStacClient = Depends(lambda: stac_client)):
    try:
        if collection_id not in _available_collection_ids(client):
            raise HTTPException(status_code=404, detail="Sentinel collection was not found")
        collection = client.collection(collection_id)
        collection["queryables"] = client.queryables(collection_id).get("properties", {})
        return collection
    except StacProviderError as exc:
        raise _error(exc) from exc


@router.post("/search", response_model=SatelliteSearchOut, status_code=201)
def search_catalogue(payload: SatelliteSearchIn, session: SessionDep, user: ReaderDep, client: CopernicusStacClient = Depends(lambda: stac_client)):
    try:
        available = _available_collection_ids(client)
    except StacProviderError as exc:
        raise _error(exc) from exc
    if any(collection not in available for collection in payload.collection_ids):
        raise HTTPException(status_code=422, detail="One or more requested collections are not available in the live catalogue")
    geometry, area_snapshot, area_status = _area(session, payload)
    validated_geometry = validate_study_area_geojson(geometry)
    if _bbox_envelope_km2(validated_geometry) > settings.copernicus_max_aoi_area_km2:
        raise HTTPException(status_code=413, detail="Search-area envelope exceeds the configured area limit")
    try:
        queryables = {collection: _queryable_names(client.queryables(collection)) for collection in payload.collection_ids}
    except StacProviderError as exc:
        raise _error(exc) from exc
    request_body = _provider_body(payload, geometry, queryables)
    search = SatelliteCatalogSearch(
        user_id=user.id,
        collection_ids=payload.collection_ids,
        search_area_source=payload.area_source,
        search_area_snapshot=area_snapshot,
        datetime_interval=request_body["datetime"],
        filters=payload.filters,
        result_count=0,
        search_status="running",
        pagination_links=[],
    )
    session.add(search)
    session.flush()
    try:
        page = client.search(request_body)
        _save_page(session, search, page.items, page.next_link, 1)
        search.search_status = "succeeded"
        search.provider_version = page.stac_version
        session.commit()
    except StacProviderError as exc:
        search.search_status = "failed"
        search.error_code = exc.code
        session.commit()
        raise _error(exc) from exc
    except Exception:
        session.rollback()
        raise
    return _search_output(session, search, 1, area_status)


def _save_page(session: Session, search: SatelliteCatalogSearch, items: list[dict[str, Any]], next_link: dict[str, Any] | None, page_number: int):
    if page_number > MAX_PAGES:
        raise StacProviderError("pagination_limit", "Catalogue pagination limit reached", 422)
    last_order = session.scalar(
        select(func.max(SatelliteCatalogSearchResult.result_order)).where(
            SatelliteCatalogSearchResult.search_id == search.id
        )
    )
    first_order = 0 if last_order is None else last_order + 1
    for index, item in enumerate(items):
        collection_id = item.get("collection") if isinstance(item, dict) else None
        if collection_id not in search.collection_ids:
            raise StacProviderError("provider_invalid_item", "Provider returned an item outside the requested collection", 502)
        normalized = normalize_item(item, collection_id)
        product = _store_product(session, normalized)
        exists = session.get(SatelliteCatalogSearchResult, (search.id, product.id))
        if exists is None:
            session.add(SatelliteCatalogSearchResult(search_id=search.id, product_id=product.id, result_order=first_order + index))
    # Sessions intentionally disable autoflush. Persist result associations
    # before counting so the stored search metric matches its returned items.
    session.flush()
    search.result_count = session.query(SatelliteCatalogSearchResult).filter_by(search_id=search.id).count()
    search.current_page = page_number
    if next_link and page_number < MAX_PAGES:
        # Store provider cursor server-side. It is never returned to the browser.
        href = next_link.get("href")
        validate_provider_link(href)
        search.pagination_links = [*(search.pagination_links or []), next_link]


def _search_metrics(session: Session, search_ids: list[UUID]) -> dict[UUID, tuple[int, int, int]]:
    if not search_ids:
        return {}
    downloaded_job = and_(
        ProcessingJob.catalogue_search_id == SatelliteCatalogSearchResult.search_id,
        ProcessingJob.catalogue_product_id == SatelliteCatalogSearchResult.product_id,
        ProcessingJob.download_storage_key.is_not(None),
    )
    statement = (
        select(
            SatelliteCatalogSearchResult.search_id,
            func.count(func.distinct(SatelliteCatalogSearchResult.product_id)),
            func.count(
                func.distinct(
                    case(
                        (SatelliteCatalogItem.footprint.is_not(None), SatelliteCatalogSearchResult.product_id),
                        else_=None,
                    )
                )
            ),
            func.count(
                func.distinct(
                    case(
                        (ProcessingJob.id.is_not(None), SatelliteCatalogSearchResult.product_id),
                        else_=None,
                    )
                )
            ),
        )
        .join(SatelliteCatalogItem, SatelliteCatalogItem.id == SatelliteCatalogSearchResult.product_id)
        .outerjoin(ProcessingJob, downloaded_job)
        .where(SatelliteCatalogSearchResult.search_id.in_(search_ids))
        .group_by(SatelliteCatalogSearchResult.search_id)
    )
    return {search_id: (int(discovered), int(with_geometry), int(downloaded)) for search_id, discovered, with_geometry, downloaded in session.execute(statement)}


def _search_output(session: Session, search: SatelliteCatalogSearch, page: int, area_status: str | None = None):
    rows = session.execute(
        select(SatelliteCatalogItem)
        .join(SatelliteCatalogSearchResult, SatelliteCatalogSearchResult.product_id == SatelliteCatalogItem.id)
        .where(SatelliteCatalogSearchResult.search_id == search.id)
        .order_by(SatelliteCatalogSearchResult.result_order)
    ).scalars().all()
    discovered_count, geometry_count, downloaded_count = _search_metrics(session, [search.id]).get(search.id, (0, 0, 0))
    snapshot = search.search_area_snapshot
    search_geometry = snapshot.get("geometry")
    if search_geometry is None and snapshot.get("bbox"):
        west, south, east, north = snapshot["bbox"]
        search_geometry = box(west, south, east, north).__geo_interface__
    return {
        "search_id": search.id,
        "products": [_product_out(session, row) for row in rows],
        # `result_count` remains a compatibility alias for discovered catalogue
        # records. It never means imagery downloaded or raster assets created.
        "result_count": discovered_count,
        "discovered_count": discovered_count,
        "geometry_count": geometry_count,
        "downloaded_count": downloaded_count,
        "page": page,
        "next_page_available": bool(search.pagination_links and len(search.pagination_links) >= page),
        "provider_version": search.provider_version,
        "searched_at": search.created_at,
        "search_area_source": search.search_area_source,
        "search_area_status": area_status or snapshot.get("verification_status") or search.search_area_source,
        "search_area_geometry": search_geometry,
    }


@router.get("/searches")
def search_history(session: SessionDep, user: ReaderDep, limit: int = Query(default=20, ge=1, le=100), offset: int = Query(default=0, ge=0, le=10000)):
    rows = session.scalars(select(SatelliteCatalogSearch).where(SatelliteCatalogSearch.user_id == user.id).order_by(SatelliteCatalogSearch.created_at.desc()).offset(offset).limit(limit)).all()
    metrics = _search_metrics(session, [row.id for row in rows])
    return [{
        "search_id": row.id,
        "collection_ids": row.collection_ids,
        "area_source": row.search_area_source,
        "area_snapshot": row.search_area_snapshot,
        "datetime": row.datetime_interval,
        "filters": row.filters,
        "result_count": metrics.get(row.id, (0, 0, 0))[0],
        "discovered_count": metrics.get(row.id, (0, 0, 0))[0],
        "geometry_count": metrics.get(row.id, (0, 0, 0))[1],
        "downloaded_count": metrics.get(row.id, (0, 0, 0))[2],
        "status": row.search_status,
        "searched_at": row.created_at,
        "next_page_available": len(row.pagination_links or []) >= row.current_page,
    } for row in rows]


@router.get("/searches/{search_id}", response_model=SatelliteSearchOut)
def get_search(search_id: UUID, session: SessionDep, user: ReaderDep):
    search = session.scalar(select(SatelliteCatalogSearch).where(SatelliteCatalogSearch.id == search_id, SatelliteCatalogSearch.user_id == user.id))
    if search is None:
        raise HTTPException(status_code=404, detail="Catalogue search not found")
    return _search_output(session, search, search.current_page)


@router.get("/searches/{search_id}/pages/{page_number}", response_model=SatelliteSearchOut)
def continue_search(search_id: UUID, page_number: int, session: SessionDep, user: ReaderDep, client: CopernicusStacClient = Depends(lambda: stac_client)):
    if page_number < 2 or page_number > MAX_PAGES:
        raise HTTPException(status_code=422, detail=f"Page must be between 2 and {MAX_PAGES}")
    search = session.scalar(select(SatelliteCatalogSearch).where(SatelliteCatalogSearch.id == search_id, SatelliteCatalogSearch.user_id == user.id))
    if search is None:
        raise HTTPException(status_code=404, detail="Catalogue search not found")
    links = search.pagination_links or []
    if len(links) < page_number - 1:
        raise HTTPException(status_code=404, detail="No further catalogue page is available")
    try:
        page = client.search({}, next_link=links[page_number - 2])
        _save_page(session, search, page.items, page.next_link, page_number)
        search.provider_version = page.stac_version or search.provider_version
        session.commit()
    except StacProviderError as exc:
        session.rollback()
        raise _error(exc) from exc
    return _search_output(session, search, page_number)


@router.get("/products/{collection_id}/{item_id}")
def get_product(collection_id: str, item_id: str, session: SessionDep, _: ReaderDep, client: CopernicusStacClient = Depends(lambda: stac_client)):
    row = session.scalar(select(SatelliteCatalogItem).where(SatelliteCatalogItem.collection_id == collection_id, SatelliteCatalogItem.external_item_id == item_id))
    if row:
        return _product_out(session, row)
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,500}", item_id):
        raise HTTPException(status_code=422, detail="Invalid STAC item identifier")
    try:
        if collection_id not in _available_collection_ids(client):
            raise HTTPException(status_code=404, detail="Sentinel collection was not found")
        value = client._request_json("GET", f"{client.base_url}/collections/{collection_id}/items/{item_id}")
        product = _store_product(session, normalize_item(value, collection_id))
        session.commit()
        return _product_out(session, product)
    except StacProviderError as exc:
        session.rollback()
        raise _error(exc) from exc
