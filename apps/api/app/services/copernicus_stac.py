from __future__ import annotations

import hashlib
import json
import logging
import random
import threading
import time
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

import httpx
from fastapi import HTTPException
from shapely.geometry import mapping

from app.core.config import settings
from app.services.geojson_validation import validate_study_area_geojson

MAX_RESPONSE_BYTES = 12 * 1024 * 1024
MAX_ITEM_JSON_BYTES = 256 * 1024
MAX_PAGES = 20
ALLOWED_COLLECTIONS = {"sentinel-1-grd", "sentinel-2-l2a", "sentinel-2-l1c"}
logger = logging.getLogger(__name__)


class StacProviderError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 502):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


@dataclass
class StacPage:
    items: list[dict[str, Any]]
    next_link: dict[str, Any] | None
    stac_version: str | None


class TTLCache:
    def __init__(self):
        self._values: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()

    def get(self, key: str):
        with self._lock:
            item = self._values.get(key)
            if not item:
                return None
            expires, value = item
            if expires <= time.monotonic():
                self._values.pop(key, None)
                return None
            return value

    def put(self, key: str, value: Any, ttl: int):
        with self._lock:
            now = time.monotonic()
            for expired_key in [key for key, (expires, _) in self._values.items() if expires <= now]:
                self._values.pop(expired_key, None)
            if key not in self._values and len(self._values) >= 256:
                oldest_key = min(self._values, key=lambda entry: self._values[entry][0])
                self._values.pop(oldest_key, None)
            self._values[key] = (now + ttl, value)


def validate_provider_link(url: str) -> str:
    parsed = urlparse(url)
    configured = urlparse(settings.copernicus_stac_base_url)
    if parsed.scheme != "https" or parsed.hostname != configured.hostname or parsed.port not in (None, 443) or parsed.username or parsed.password or parsed.fragment:
        raise StacProviderError("invalid_pagination_link", "Provider returned an untrusted pagination link", 502)
    if not parsed.path.startswith(configured.path.rstrip("/") + "/") and parsed.path != configured.path:
        raise StacProviderError("invalid_pagination_link", "Provider pagination link is outside the STAC API", 502)
    return url


def _sanitize(value: Any, depth: int = 0) -> Any:
    if depth > 12:
        return None
    if isinstance(value, dict):
        safe = {}
        for key, child in list(value.items())[:300]:
            if str(key).lower() in {"authorization", "access_token", "refresh_token", "password", "client_secret"}:
                continue
            safe[str(key)[:200]] = _sanitize(child, depth + 1)
        return safe
    if isinstance(value, list):
        return [_sanitize(child, depth + 1) for child in value[:500]]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value[:4000] if isinstance(value, str) else value
    return str(value)[:1000]


def normalize_item(item: dict[str, Any], collection_id: str) -> dict[str, Any]:
    properties = item.get("properties") if isinstance(item.get("properties"), dict) else {}
    links = item.get("links") if isinstance(item.get("links"), list) else []
    item_link = next(
        (link.get("href") for link in links if isinstance(link, dict) and link.get("rel") == "self" and isinstance(link.get("href"), str)),
        None,
    )
    assets = item.get("assets") if isinstance(item.get("assets"), dict) else {}
    bands = []
    for asset_key, asset in list(assets.items())[:100]:
        if isinstance(asset, dict):
            bands.append({"key": str(asset_key)[:120], "title": asset.get("title"), "description": asset.get("description"), "roles": asset.get("roles")})
    raw_geometry = item.get("geometry")
    footprint_status = "missing"
    geometry = None
    if raw_geometry is not None:
        try:
            # STAC item footprints use WGS 84 GeoJSON. Validate the actual
            # provider geometry and normalize Polygon to the database's
            # MULTIPOLYGON column without deriving a footprint from bbox.
            geometry = mapping(validate_study_area_geojson(raw_geometry))
            footprint_status = "valid"
        except HTTPException:
            # Keep catalogue metadata discoverable when one item's geometry
            # is unusable; expose the geometry problem explicitly.
            footprint_status = "invalid"
    metadata = {
        "datetime": properties.get("datetime"),
        "start_datetime": properties.get("start_datetime"),
        "end_datetime": properties.get("end_datetime"),
        "platform": properties.get("platform"),
        "instruments": properties.get("instruments"),
        "processing_level": properties.get("processing:level"),
        "product_type": properties.get("product:type"),
        "cloud_cover": properties.get("eo:cloud_cover"),
        "mgrs_tile": properties.get("s2:mgrs_tile"),
        "orbit_state": properties.get("sat:orbit_state"),
        "relative_orbit": properties.get("sat:relative_orbit"),
        "instrument_mode": properties.get("sar:instrument_mode"),
        "polarizations": properties.get("sar:polarizations"),
        "incidence_angle": properties.get("view:incidence_angle"),
        "assets": bands,
        "footprint_status": footprint_status,
    }
    return {
        "provider": "cdse-stac",
        "external_item_id": str(item.get("id", ""))[:500],
        "collection_id": collection_id,
        "title": properties.get("title") or properties.get("product:name") or item.get("id"),
        "acquired_at": properties.get("datetime") or properties.get("start_datetime"),
        "geometry": geometry,
        "bbox": item.get("bbox"),
        "platform": properties.get("platform"),
        "product_type": properties.get("product:type"),
        "cloud_cover": properties.get("eo:cloud_cover"),
        "item_url": item_link,
        "normalized_metadata": _sanitize(metadata),
        "source_metadata": _sanitize({"id": item.get("id"), "collection": item.get("collection"), "properties": properties, "links": [link for link in links if isinstance(link, dict) and link.get("rel") in {"self", "parent", "collection", "license"}], "assets": {key: {k: v for k, v in value.items() if k in {"title", "type", "roles", "description"}} for key, value in list(assets.items())[:100] if isinstance(value, dict)}}),
    }


class CopernicusStacClient:
    def __init__(self, client: httpx.Client | None = None):
        self.base_url = settings.copernicus_stac_base_url.rstrip("/")
        self._client = client or httpx.Client(timeout=httpx.Timeout(settings.copernicus_request_timeout_seconds, connect=5.0), follow_redirects=False, headers={"Accept": "application/geo+json, application/json"})
        self._cache = TTLCache()

    def close(self):
        self._client.close()

    def _request_json(self, method: str, url: str, *, json_body: dict | None = None, params: dict | None = None) -> dict[str, Any]:
        validate_provider_link(url)
        for attempt in range(3):
            try:
                with self._client.stream(method, url, json=json_body, params=params) as response:
                    chunks = []
                    total_bytes = 0
                    for chunk in response.iter_bytes():
                        total_bytes += len(chunk)
                        if total_bytes > MAX_RESPONSE_BYTES:
                            raise StacProviderError("provider_response_too_large", "Copernicus response exceeded the configured safety bound", 502)
                        chunks.append(chunk)
                    response_content = b"".join(chunks)
            except httpx.TimeoutException as exc:
                if attempt < 2:
                    time.sleep(min(0.25 * (2**attempt) + random.random() * 0.1, 1.2))
                    continue
                logger.warning("CDSE STAC request timed out", extra={"provider": "cdse-stac", "failure": "timeout", "attempts": 3})
                raise StacProviderError("provider_timeout", "Copernicus catalogue request timed out", 504) from exc
            except httpx.HTTPError as exc:
                if attempt < 2:
                    time.sleep(min(0.25 * (2**attempt) + random.random() * 0.1, 1.2))
                    continue
                logger.warning("CDSE STAC transport failed", extra={"provider": "cdse-stac", "failure": "transport", "attempts": 3})
                raise StacProviderError("provider_unavailable", "Copernicus catalogue is unavailable", 502) from exc
            if response.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                retry_after = response.headers.get("Retry-After")
                try:
                    delay = min(float(retry_after), 3.0) if retry_after else min(0.3 * (2**attempt), 1.2)
                except ValueError:
                    try:
                        retry_at = parsedate_to_datetime(retry_after)
                        delay = max(0, min((retry_at - datetime.now(UTC)).total_seconds(), 3.0))
                    except (TypeError, ValueError):
                        delay = min(0.3 * (2**attempt), 1.2)
                time.sleep(max(delay, 0))
                continue
            if response.status_code == 404:
                raise StacProviderError("provider_not_found", "The requested catalogue resource was not found", 404)
            if response.status_code in (401, 403):
                raise StacProviderError("provider_access_denied", "The catalogue denied access to this resource", 502)
            if response.status_code == 429:
                raise StacProviderError("provider_rate_limited", "Copernicus catalogue rate limit reached; retry later", 429)
            if response.status_code == 400:
                raise StacProviderError("provider_invalid_query", "Copernicus catalogue rejected the search filters", 422)
            if response.status_code >= 500:
                logger.warning("CDSE STAC returned a server error", extra={"provider": "cdse-stac", "status_code": response.status_code})
                raise StacProviderError("provider_unavailable", "Copernicus catalogue is temporarily unavailable", 502)
            try:
                value = json.loads(response_content)
            except ValueError as exc:
                raise StacProviderError("provider_invalid_response", "Copernicus returned malformed JSON", 502) from exc
            if not isinstance(value, dict):
                raise StacProviderError("provider_invalid_response", "Copernicus returned an unexpected response", 502)
            return value
        raise StacProviderError("provider_unavailable", "Copernicus catalogue is temporarily unavailable", 502)

    def landing_page(self) -> dict[str, Any]:
        key = "landing"
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        value = self._request_json("GET", self.base_url + "/")
        self._cache.put(key, value, settings.copernicus_cache_ttl_seconds)
        return value

    def collections(self) -> list[dict[str, Any]]:
        cached = self._cache.get("collections")
        if cached is not None:
            return cached
        url = self.base_url + "/collections?limit=1000"
        collections: list[dict[str, Any]] = []
        visited: set[str] = set()
        for _ in range(100):
            if url in visited:
                raise StacProviderError("provider_invalid_response", "Catalogue repeated a collection pagination link", 502)
            visited.add(url)
            value = self._request_json("GET", url)
            page_collections = value.get("collections")
            if not isinstance(page_collections, list) or not all(isinstance(item, dict) for item in page_collections):
                raise StacProviderError("provider_invalid_response", "Catalogue collections response is malformed", 502)
            collections.extend(page_collections)
            if len(collections) > 10_000:
                raise StacProviderError("provider_response_too_large", "Catalogue collection list exceeded its safety bound", 502)
            next_link = next((link for link in value.get("links", []) if isinstance(link, dict) and link.get("rel") == "next"), None)
            if not next_link:
                break
            href = next_link.get("href")
            if not isinstance(href, str):
                raise StacProviderError("invalid_pagination_link", "Catalogue collection pagination link is malformed", 502)
            url = validate_provider_link(href)
        else:
            raise StacProviderError("provider_page_limit", "Catalogue collection pagination exceeded its page limit", 502)
        self._cache.put("collections", collections, settings.copernicus_cache_ttl_seconds)
        return collections

    def collection(self, collection_id: str) -> dict[str, Any]:
        key = f"collection:{collection_id}"
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        value = self._request_json("GET", f"{self.base_url}/collections/{collection_id}")
        self._cache.put(key, value, settings.copernicus_cache_ttl_seconds)
        return value

    def queryables(self, collection_id: str) -> dict[str, Any]:
        key = f"queryables:{collection_id}"
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        value = self._request_json("GET", f"{self.base_url}/collections/{collection_id}/queryables")
        self._cache.put(key, value, settings.copernicus_cache_ttl_seconds)
        return value

    def search(self, body: dict[str, Any], next_link: dict[str, Any] | None = None) -> StacPage:
        search_key = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        cached = None if next_link else self._cache.get(f"search:{search_key}")
        if cached is not None:
            return cached
        if next_link:
            href = next_link.get("href")
            method = str(next_link.get("method", "GET")).upper()
            if not isinstance(href, str) or method not in {"GET", "POST"}:
                raise StacProviderError("invalid_pagination_link", "Provider pagination metadata is invalid", 502)
            value = self._request_json(method, validate_provider_link(href), json_body=next_link.get("body") if method == "POST" else None)
        else:
            value = self._request_json("POST", self.base_url + "/search", json_body=body)
        items = value.get("features")
        if not isinstance(items, list) or len(items) > settings.copernicus_search_max_results:
            raise StacProviderError("provider_invalid_response", "Catalogue returned an invalid or oversized item list", 502)
        links = value.get("links", [])
        next_value = next((link for link in links if isinstance(link, dict) and link.get("rel") == "next"), None)
        if next_value and len(json.dumps(next_value, separators=(",", ":")).encode("utf-8")) > 65_536:
            raise StacProviderError("invalid_pagination_link", "Provider pagination metadata exceeded its safety bound", 502)
        page = StacPage(items, next_value, value.get("stac_version"))
        if not next_link:
            self._cache.put(f"search:{search_key}", page, min(settings.copernicus_cache_ttl_seconds, 300))
        return page


client = CopernicusStacClient()
