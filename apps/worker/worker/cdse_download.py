from __future__ import annotations

import logging
import re
import time
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin, urlparse

import httpx

from app.core.config import settings
from app.models import SatelliteCatalogItem
from worker.storage import LocalRasterStorage, StoredFile

logger = logging.getLogger(__name__)
PRODUCT_UUID = re.compile(r"^[0-9a-fA-F-]{36}$")
MAX_CATALOG_BYTES = 8 * 1024 * 1024


class DownloadUnavailable(RuntimeError):
    def __init__(self, category: str, message: str, retry_after: float | None = None):
        super().__init__(message)
        self.category = category
        self.retry_after = retry_after


class CdseProductDownloader:
    """CDSE native OData downloader; credentials/tokens remain process-local."""

    def __init__(self, client: httpx.Client | None = None):
        self.client = client or httpx.Client(timeout=httpx.Timeout(30, connect=10), follow_redirects=False)
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._token_expiry = 0.0

    def _token(self, force: bool = False) -> str:
        if not settings.cdse_username or not settings.cdse_password:
            raise DownloadUnavailable("provider_not_configured", "CDSE download credentials are not configured")
        if not force and self._access_token and self._token_expiry > time.monotonic() + 45:
            return self._access_token
        form = (
            {"refresh_token": self._refresh_token, "grant_type": "refresh_token", "client_id": "cdse-public"}
            if force and self._refresh_token
            else {
                "username": settings.cdse_username.get_secret_value(),
                "password": settings.cdse_password.get_secret_value(),
                "grant_type": "password",
                "client_id": "cdse-public",
            }
        )
        response = self.client.post(settings.cdse_identity_url, data=form, headers={"Content-Type": "application/x-www-form-urlencoded"})
        if response.status_code != 200 and form.get("grant_type") == "refresh_token":
            # A rejected/expired refresh token stays in memory only; reauthenticate once.
            self._refresh_token = None
            form = {
                "username": settings.cdse_username.get_secret_value(),
                "password": settings.cdse_password.get_secret_value(),
                "grant_type": "password",
                "client_id": "cdse-public",
            }
            response = self.client.post(settings.cdse_identity_url, data=form, headers={"Content-Type": "application/x-www-form-urlencoded"})
        if response.status_code != 200:
            logger.warning("CDSE authentication rejected with status %s", response.status_code)
            raise DownloadUnavailable("provider_authentication_failed", "CDSE authentication failed")
        try:
            payload = response.json()
            token = payload["access_token"]
            expires_in = max(60, min(int(payload.get("expires_in", 300)), 86_400))
        except (ValueError, KeyError, TypeError):
            raise DownloadUnavailable("provider_authentication_failed", "CDSE returned an invalid authentication response") from None
        self._access_token = token
        self._refresh_token = payload.get("refresh_token") if isinstance(payload.get("refresh_token"), str) else self._refresh_token
        self._token_expiry = time.monotonic() + expires_in
        return token

    @staticmethod
    def _candidate_names(item: SatelliteCatalogItem) -> list[str]:
        metadata = item.source_metadata or {}
        properties = metadata.get("properties", {}) if isinstance(metadata, dict) else {}
        candidates = [
            properties.get("product:identifier"),
            properties.get("productIdentifier"),
            properties.get("title"),
            item.external_item_id,
        ]
        result: list[str] = []
        for value in candidates:
            if isinstance(value, str) and value.strip() and value.strip() not in result:
                result.append(value.strip())
        return result

    def resolve_product_id(self, item: SatelliteCatalogItem) -> str:
        if item.collection_id not in {"sentinel-1-grd", "sentinel-2-l2a", "sentinel-2-l1c"}:
            raise DownloadUnavailable("unsupported_collection", "Selected collection is not enabled for download")
        if not item.external_item_id or len(item.external_item_id) > 500:
            raise DownloadUnavailable("invalid_catalogue_identity", "Catalogue item identity is invalid")
        access_token = self._token()
        matches: dict[str, dict] = {}
        for name in self._candidate_names(item):
            query = self.client.get(
                settings.cdse_odata_catalogue_url,
                params={"$filter": f"Name eq '{name.replace(chr(39), chr(39) * 2)}'", "$select": "Id,Name,ContentLength,ContentDate,Online,Checksum", "$top": "2"},
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if query.status_code == 401:
                access_token = self._token(force=True)
                query = self.client.get(
                    settings.cdse_odata_catalogue_url,
                    params={"$filter": f"Name eq '{name.replace(chr(39), chr(39) * 2)}'", "$select": "Id,Name,ContentLength,ContentDate,Online,Checksum", "$top": "2"},
                    headers={"Authorization": f"Bearer {access_token}"},
                )
            if query.status_code >= 500 or query.status_code == 429:
                raise DownloadUnavailable("provider_unavailable", "CDSE product catalogue is temporarily unavailable")
            if query.status_code != 200:
                continue
            if len(query.content) > MAX_CATALOG_BYTES:
                raise DownloadUnavailable("provider_response_too_large", "CDSE product lookup response exceeded its limit")
            try:
                records = query.json().get("value", [])
            except (ValueError, AttributeError):
                raise DownloadUnavailable("provider_invalid_response", "CDSE product lookup returned invalid metadata") from None
            for record in records:
                if isinstance(record, dict) and record.get("Name") == name and isinstance(record.get("Id"), str):
                    upper_name = name.upper()
                    collection_matches = (
                        (item.collection_id == "sentinel-1-grd" and upper_name.startswith("S1") and "_GRD" in upper_name)
                        or (item.collection_id == "sentinel-2-l2a" and upper_name.startswith("S2") and "_MSIL2A_" in upper_name)
                        or (item.collection_id == "sentinel-2-l1c" and upper_name.startswith("S2") and "_MSIL1C_" in upper_name)
                    )
                    content_date = record.get("ContentDate")
                    if not collection_matches or not isinstance(content_date, dict) or item.acquired_at is None:
                        continue
                    try:
                        start = datetime.fromisoformat(str(content_date["Start"]).replace("Z", "+00:00"))
                        end = datetime.fromisoformat(str(content_date["End"]).replace("Z", "+00:00"))
                    except (KeyError, TypeError, ValueError):
                        continue
                    acquired = item.acquired_at
                    if acquired.tzinfo is None:
                        continue
                    acquired = acquired.astimezone(UTC)
                    if not start.astimezone(UTC) <= acquired <= end.astimezone(UTC):
                        continue
                    product_uuid = record["Id"]
                    if PRODUCT_UUID.fullmatch(product_uuid):
                        matches[product_uuid.lower()] = record
        if len(matches) != 1:
            category = "product_not_found" if not matches else "ambiguous_product_identity"
            message = "No exact OData product match was found" if not matches else "OData identity resolution returned multiple products"
            raise DownloadUnavailable(category, message)
        record = next(iter(matches.values()))
        size = record.get("ContentLength")
        if isinstance(size, int) and size > settings.aquasentinel_max_download_bytes:
            raise DownloadUnavailable("download_too_large", "Selected product exceeds the configured download-size limit")
        if record.get("Online") is False:
            raise DownloadUnavailable("product_offline", "Selected CDSE product is not currently online")
        return record["Id"]

    def download(self, product_uuid: str, storage: LocalRasterStorage, progress: Callable[[int], None] | None = None) -> tuple[StoredFile, dict]:
        if not PRODUCT_UUID.fullmatch(product_uuid):
            raise DownloadUnavailable("invalid_product_identity", "Provider product identifier is not a UUID")
        token = self._token()
        url = f"{settings.cdse_odata_download_url}({product_uuid})/$value"
        transient_attempt = 0
        auth_attempt = 0
        while transient_attempt < 3 and auth_attempt < 2:
            headers = {"Authorization": f"Bearer {token}"}
            try:
                return self._stream_download(url, headers, storage, progress)
            except DownloadUnavailable as exc:
                if exc.category == "provider_authentication_failed" and auth_attempt == 0:
                    auth_attempt += 1
                    token = self._token(force=True)
                    continue
                if exc.category in {"provider_unavailable", "download_timeout", "download_network_error"}:
                    transient_attempt += 1
                    if transient_attempt < 3:
                        delay = exc.retry_after if exc.retry_after is not None else 2**transient_attempt
                        time.sleep(min(20.0, max(0.0, delay)))
                        continue
                raise
        raise DownloadUnavailable("provider_authentication_failed", "CDSE download authorization failed")

    def _stream_download(self, url: str, headers: dict[str, str], storage: LocalRasterStorage, progress: Callable[[int], None] | None):
        staging = storage.stage_path(".zip")
        current_url = url
        current_headers = dict(headers)
        try:
            for redirect_count in range(6):
                with self.client.stream("GET", current_url, headers=current_headers) as response:
                    if response.status_code in {301, 302, 303, 307, 308}:
                        location = response.headers.get("location")
                        if not location:
                            raise DownloadUnavailable("invalid_download_redirect", "CDSE response omitted redirect location")
                        next_url = urljoin(current_url, location)
                        parsed = urlparse(next_url)
                        if parsed.scheme != "https" or not parsed.hostname or not parsed.hostname.endswith(".dataspace.copernicus.eu") or parsed.username or parsed.password:
                            raise DownloadUnavailable("untrusted_download_redirect", "CDSE returned a non-CDSE download redirect")
                        current_url = next_url
                        continue
                    if response.status_code == 401:
                        raise DownloadUnavailable("provider_authentication_failed", "CDSE download authorization expired")
                    if response.status_code == 429 or response.status_code >= 500:
                        retry_after = _retry_after_seconds(response.headers.get("retry-after"))
                        raise DownloadUnavailable("provider_unavailable", "CDSE download service is temporarily unavailable", retry_after)
                    if response.status_code != 200:
                        raise DownloadUnavailable("provider_download_rejected", f"CDSE download returned HTTP {response.status_code}")
                    content_length = response.headers.get("content-length")
                    declared = int(content_length) if content_length and content_length.isdigit() else None
                    if declared is not None and declared > settings.aquasentinel_max_download_bytes:
                        raise DownloadUnavailable("download_too_large", "Selected product exceeds the configured download-size limit")
                    written = 0
                    with staging.open("xb") as destination:
                        for chunk in response.iter_bytes(1024 * 1024):
                            written += len(chunk)
                            if written > settings.aquasentinel_max_download_bytes:
                                raise DownloadUnavailable("download_too_large", "Download exceeded the configured size limit")
                            destination.write(chunk)
                            if progress and declared:
                                progress(min(99, int(written * 100 / declared)))
                    break
            else:
                raise DownloadUnavailable("too_many_redirects", "CDSE download exceeded redirect limit")
            if not zipfile_is_valid(staging):
                raise DownloadUnavailable("invalid_archive", "Downloaded CDSE product is not a valid ZIP archive")
            key = storage.new_key("downloads", ".zip")
            stored = storage.promote(staging, key)
            return stored, {"downloaded_at": datetime.now(UTC).isoformat(), "content_type": "application/zip"}
        except httpx.TimeoutException:
            raise DownloadUnavailable("download_timeout", "CDSE product download timed out") from None
        except httpx.HTTPError:
            raise DownloadUnavailable("download_network_error", "CDSE product download failed") from None
        finally:
            staging.unlink(missing_ok=True)


def zipfile_is_valid(path: Path) -> bool:
    import zipfile

    return zipfile.is_zipfile(path)


def _retry_after_seconds(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return min(20.0, max(0.0, float(value)))
    except ValueError:
        try:
            seconds = (parsedate_to_datetime(value) - datetime.now(UTC)).total_seconds()
            return min(20.0, max(0.0, seconds))
        except (TypeError, ValueError, OverflowError):
            return None
