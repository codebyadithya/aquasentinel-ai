from datetime import UTC, datetime, timedelta
import json
from uuid import UUID

import httpx
import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.core.config import settings
from app.models import SatelliteCatalogItem, SatelliteCatalogSearch, SatelliteCatalogSearchResult, User
from app.security.passwords import hash_password
from app.services.copernicus_stac import CopernicusStacClient, StacProviderError, normalize_item, validate_provider_link
from app.schemas.satellite import SatelliteSearchIn
from app.api.satellite import _provider_body


def fixture_item(item_id="S2B_MSIL2A_20261121T052119_N0513_R062_T43PDQ_20261121T090020", collection="sentinel-2-l2a"):
    return {
        "type": "Feature",
        "stac_version": "1.1.0",
        "id": item_id,
        "collection": collection,
        "bbox": [74.1825852881434, 12.574144385838796, 75.0902122512931, 13.568434978835024],
        "geometry": {"type": "Polygon", "coordinates": [[[74.18258528814339, 12.574144385838796], [75.08985228299524, 12.57555163480923], [75.09021225129311, 13.568434978835024], [74.40384597023314, 13.567287916869828], [74.18258528814339, 12.574144385838796]]]},
        "properties": {"datetime": "2026-11-21T05:21:19Z", "platform": "sentinel-2b", "eo:cloud_cover": 1.44, "processing:level": "L2A", "product:type": "S2MSI2A"},
        "links": [{"rel": "self", "href": "https://stac.dataspace.copernicus.eu/v1/collections/sentinel-2-l2a/items/" + item_id}],
        "assets": {"B04": {"title": "Red band", "type": "image/tiff", "roles": ["data"], "href": "https://storage.example/data.tif"}},
    }


def test_normalization_keeps_common_metadata_and_bounds_assets():
    result = normalize_item(fixture_item(), "sentinel-2-l2a")
    assert result["external_item_id"] == "S2B_MSIL2A_20261121T052119_N0513_R062_T43PDQ_20261121T090020"
    assert result["geometry"]["type"] == "MultiPolygon"
    assert result["normalized_metadata"]["footprint_status"] == "valid"
    assert result["normalized_metadata"]["cloud_cover"] == 1.44
    assert result["normalized_metadata"]["processing_level"] == "L2A"
    assert result["source_metadata"]["assets"]["B04"]["title"] == "Red band"
    assert "href" not in result["source_metadata"]["assets"]["B04"]


def test_normalization_marks_missing_and_invalid_geometry_without_bbox_fallback():
    missing = fixture_item()
    missing["geometry"] = None
    invalid = fixture_item()
    invalid["geometry"] = {"type": "Polygon", "coordinates": [[[181, 12], [182, 12], [182, 13], [181, 12]]]}

    missing_result = normalize_item(missing, "sentinel-2-l2a")
    invalid_result = normalize_item(invalid, "sentinel-2-l2a")

    assert missing_result["geometry"] is None
    assert missing_result["normalized_metadata"]["footprint_status"] == "missing"
    assert invalid_result["geometry"] is None
    assert invalid_result["normalized_metadata"]["footprint_status"] == "invalid"
    assert invalid_result["bbox"] == fixture_item()["bbox"]


def test_pagination_link_must_be_https_and_on_configured_host():
    assert validate_provider_link(settings.copernicus_stac_base_url + "search?token=opaque")
    with pytest.raises(StacProviderError, match="untrusted"):
        validate_provider_link("https://evil.example/v1/search")
    with pytest.raises(StacProviderError, match="untrusted"):
        validate_provider_link("http://stac.dataspace.copernicus.eu/v1/search")


def test_provider_client_reads_landing_and_collection_metadata_and_caches():
    calls = []

    def handler(request):
        calls.append(str(request.url))
        if request.url.path.endswith("/collections"):
            return httpx.Response(200, json={"collections": [{"id": "sentinel-1-grd"}]})
        return httpx.Response(200, json={"type": "Catalog", "stac_version": "1.0.0", "id": "cdse-stac"})

    client = CopernicusStacClient(httpx.Client(transport=httpx.MockTransport(handler)))
    assert client.landing_page()["id"] == "cdse-stac"
    assert client.landing_page()["id"] == "cdse-stac"
    assert client.collections()[0]["id"] == "sentinel-1-grd"
    assert len(calls) == 2
    client.close()


def test_collection_discovery_follows_provider_pagination():
    calls = []
    def handler(request):
        calls.append(str(request.url))
        if "page=2" in str(request.url):
            return httpx.Response(200, json={"collections": [{"id": "sentinel-2-l2a"}], "links": []})
        return httpx.Response(200, json={"collections": [{"id": "sentinel-1-grd"}], "links": [{"rel": "next", "href": "https://stac.dataspace.copernicus.eu/v1/collections?page=2"}]})
    client = CopernicusStacClient(httpx.Client(transport=httpx.MockTransport(handler)))
    assert [item["id"] for item in client.collections()] == ["sentinel-1-grd", "sentinel-2-l2a"]
    assert len(calls) == 2
    client.close()


def test_rate_limit_retries_respect_retry_after(monkeypatch):
    calls = []
    delays = []
    def handler(_request):
        calls.append(1)
        return httpx.Response(429, headers={"Retry-After": "0"}, json={})
    monkeypatch.setattr("app.services.copernicus_stac.time.sleep", delays.append)
    client = CopernicusStacClient(httpx.Client(transport=httpx.MockTransport(handler)))
    with pytest.raises(StacProviderError) as error:
        client.landing_page()
    assert error.value.code == "provider_rate_limited"
    assert len(calls) == 3
    assert delays == [0, 0]
    client.close()


def test_search_body_uses_geojson_intersects_and_allowlisted_queryables():
    start = datetime.now(UTC) - timedelta(days=5)
    end = datetime.now(UTC)
    payload = SatelliteSearchIn(collection_ids=["sentinel-2-l2a"], area_source="temporary_geojson", geometry=fixture_item()["geometry"], start=start, end=end, limit=10, filters={"cloud_cover_max": 25})
    body = _provider_body(payload, payload.geometry, {"sentinel-2-l2a": {"eo:cloud_cover", "platform"}})
    assert body["intersects"]["type"] == "Polygon"
    assert body["query"] == {"eo:cloud_cover": {"lte": 25}}
    assert "bbox" not in body
    with pytest.raises(HTTPException, match="not supported"):
        _provider_body(payload, payload.geometry, {"sentinel-2-l2a": {"platform"}})


def test_search_request_validation_rejects_date_and_filter_issues():
    common = {"collection_ids": ["sentinel-1-grd"], "area_source": "viewport", "bbox": [74, 12, 75, 13], "start": "2026-11-10T00:00:00Z", "end": "2026-11-01T00:00:00Z", "limit": 10}
    with pytest.raises(ValueError, match="precede"):
        SatelliteSearchIn.model_validate(common)
    with pytest.raises(ValueError, match="Unsupported filter"):
        SatelliteSearchIn.model_validate({**common, "start": "2026-10-01T00:00:00Z", "end": "2026-11-01T00:00:00Z", "filters": {"cql": "true"}})


def _csrf(client):
    return {"X-CSRF-Token": client.get("/api/v1/auth/csrf").json()["csrf_token"]}


def _create_user(session_factory, role="operator"):
    with session_factory() as session:
        session.add(User(email=f"sat-{role}@example.test", full_name="Satellite User", password_hash=hash_password("Satellite-Test-Password-2026!"), role=role, is_active=True, must_change_password=False))
        session.commit()


def _login(client, session_factory, role="operator"):
    _create_user(session_factory, role)
    csrf = _csrf(client)
    response = client.post("/api/v1/auth/login", headers=csrf, json={"email": f"sat-{role}@example.test", "password": "Satellite-Test-Password-2026!"})
    assert response.status_code == 200, response.text


def test_search_api_persists_products_history_aoi_provenance_and_pages(client, test_database, monkeypatch):
    from app.api import satellite as satellite_api

    search_payloads = []
    def handler(request):
        path = request.url.path
        if path.endswith("/collections"):
            return httpx.Response(200, json={"collections": [{"id": "sentinel-2-l2a", "title": "Sentinel-2 Level-2A", "stac_version": "1.1.0"}]})
        if path.endswith("/queryables"):
            return httpx.Response(200, json={"properties": {"eo:cloud_cover": {"type": "number"}, "platform": {"type": "string"}}})
        if path.endswith("/search"):
            search_payloads.append(json.loads(request.content) if request.content else {})
            if "page=2" in str(request.url):
                return httpx.Response(200, json={"type": "FeatureCollection", "stac_version": "1.1.0", "features": [fixture_item("S2A_TEST_PAGE2")], "links": []})
            return httpx.Response(200, json={"type": "FeatureCollection", "stac_version": "1.1.0", "features": [fixture_item()], "links": [{"rel": "next", "href": "https://stac.dataspace.copernicus.eu/v1/search?page=2", "method": "POST", "body": {"collections": ["sentinel-2-l2a"], "limit": 10}}]})
        if "/items/" in path:
            return httpx.Response(200, json=fixture_item(path.rsplit("/", 1)[-1]))
        return httpx.Response(404, json={})

    provider = CopernicusStacClient(httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(satellite_api, "stac_client", provider)
    # Match the production session factory: pending ORM changes are not
    # autoflushed before queries, so result-count correctness requires flush.
    test_database.configure(autoflush=False)
    _login(client, test_database)
    today = datetime.now(UTC)
    response = client.post("/api/v1/satellite/search", headers=_csrf(client), json={"collection_ids": ["sentinel-2-l2a"], "area_source": "viewport", "bbox": [74.7, 12.7, 75, 13], "start": (today - timedelta(days=15)).isoformat(), "end": today.isoformat(), "limit": 10, "filters": {"cloud_cover_max": 20}})
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["search_area_source"] == "viewport"
    assert result["search_area_geometry"]["type"] == "Polygon"
    assert result["next_page_available"] is True
    assert len(result["products"]) == 1
    assert result["result_count"] == result["discovered_count"] == 1
    assert result["geometry_count"] == 1
    assert result["downloaded_count"] == 0
    product_id = result["products"][0]["id"]
    assert result["products"][0]["cloud_cover"] == 1.44

    second_page = client.get(f"/api/v1/satellite/searches/{result['search_id']}/pages/2")
    assert second_page.status_code == 200, second_page.text
    assert second_page.json()["result_count"] == 2
    assert second_page.json()["discovered_count"] == 2
    assert second_page.json()["geometry_count"] == 2
    assert second_page.json()["next_page_available"] is False
    assert len(second_page.json()["products"]) == 2
    history = client.get("/api/v1/satellite/searches")
    assert history.status_code == 200
    assert history.json()[0]["area_snapshot"]["bbox"] == [74.7, 12.7, 75, 13]
    assert history.json()[0]["discovered_count"] == 2
    assert history.json()[0]["geometry_count"] == 2
    assert history.json()[0]["downloaded_count"] == 0
    with test_database() as session:
        assert session.scalar(select(SatelliteCatalogItem).where(SatelliteCatalogItem.id == UUID(product_id)))
        assert session.query(SatelliteCatalogItem).count() == 2
        assert session.query(SatelliteCatalogSearchResult).count() == 2
        assert session.scalar(select(SatelliteCatalogSearch)).result_count == 2
    provider.close()


def test_satellite_api_requires_human_session(client):
    assert client.get("/api/v1/satellite/collections").status_code == 401
    assert client.get("/api/v1/satellite/catalog/status").status_code == 401
