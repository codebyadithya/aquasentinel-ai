from __future__ import annotations

import sys
import zipfile
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import httpx
import numpy as np
import pytest
from pydantic import SecretStr

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))

from app.models.processing import JOB_STATUSES
from app.schemas.processing import ProcessingJobOut
from app.services.processing_queue import transition_job
from worker.environmental import rainfall_period_sum, temporal_median_composite, terrain_slope_degrees
from worker.chirps import chirps_monthly_url
from worker.cdse_download import CdseProductDownloader, DownloadUnavailable, _retry_after_seconds
from worker.storage import LocalRasterStorage
from worker.indicators import scl_valid_mask, spectral_index, surface_reflectance
from worker.sentinel1 import create_s1_grd_graph, linear_backscatter_to_db
from worker.storage import UnsafeArchiveError, extract_zip_safely


def test_processing_job_statuses_and_orm_response_configuration():
    assert "blocked_dependency" in JOB_STATUSES
    assert ProcessingJobOut.model_config["from_attributes"] is True
    job = SimpleNamespace(status="queued")
    with pytest.raises(ValueError, match="Invalid processing-job transition"):
        transition_job(job, "succeeded")


def test_surface_reflectance_uses_offset_and_preserves_zero_as_nodata():
    result = surface_reflectance(np.array([0, 1000, 2500]), 10_000, -100, nodata=0)
    assert np.isnan(result[0])
    assert result[1] == pytest.approx(0.09)
    assert result[2] == pytest.approx(0.24)


def test_scl_mask_and_spectral_indices_preserve_invalid_pixels():
    assert scl_valid_mask([4, 5, 6, 8]).tolist() == [True, True, True, False]
    result = spectral_index("ndwi", {"B03": [0.6, 0.2, 0.0], "B08": [0.2, 0.2, 0.0]})
    assert result[0] == pytest.approx(0.5)
    assert result[1] == pytest.approx(0.0)
    assert np.isnan(result[2])


def test_rainfall_sum_does_not_fill_missing_and_slope_units_are_degrees():
    rainfall, report = rainfall_period_sum([[[2.0, np.nan]], [[3.0, np.nan]]])
    assert rainfall[0, 0] == pytest.approx(5.0)
    assert np.isnan(rainfall[0, 1])
    assert report["missing_values_filled"] is False
    slope = terrain_slope_degrees(np.tile(np.arange(3, dtype=np.float32), (3, 1)), 1, 1)
    assert slope[1, 1] == pytest.approx(45.0)


def test_temporal_composite_counts_observations_and_rejects_mismatched_baselines():
    result, count, metadata = temporal_median_composite(
        [np.array([[1.0, np.nan]]), np.array([[3.0, 5.0]])],
        processing_baselines=["05.00", "05.00"],
        pixel_size_m=[20.0, 20.0],
    )
    assert result.tolist() == [[2.0, 5.0]]
    assert count.tolist() == [[2, 1]]
    assert metadata["interpolated_observations"] is False
    with pytest.raises(ValueError, match="incompatible"):
        temporal_median_composite([[[1]], [[2]]], processing_baselines=["a", "b"], pixel_size_m=[20, 20])


def test_snap_graph_is_sigma0_and_speckle_is_opt_in(tmp_path):
    graph = create_s1_grd_graph(tmp_path / "manifest.safe", tmp_path / "out.tif")
    assert "Apply-Orbit-File" in graph and "ThermalNoiseRemoval" in graph and "Terrain-Correction" in graph
    assert "outputSigmaBand>true" in graph and "Speckle-Filter" not in graph
    filtered = create_s1_grd_graph(tmp_path / "manifest.safe", tmp_path / "out.tif", speckle_filter=True)
    assert "Speckle-Filter" in filtered
    values = linear_backscatter_to_db(np.array([1.0, 0.1, 0.0, -1.0]))
    assert values[:2].tolist() == pytest.approx([0, -10])
    assert np.isnan(values[2:]).all()


def test_safe_archive_extraction_rejects_path_traversal(tmp_path):
    archive = tmp_path / "malicious.zip"
    with zipfile.ZipFile(archive, "w") as output:
        output.writestr("../escape.txt", "no")
    with pytest.raises(UnsafeArchiveError, match="unsafe path"):
        extract_zip_safely(archive, tmp_path / "out")


def test_external_source_urls_are_bounded_and_retry_after_is_capped():
    assert chirps_monthly_url(2020, 2).endswith("monthly/global/tifs/chirps-v3.0.2020.02.tif")
    with pytest.raises(ValueError):
        chirps_monthly_url(1980, 1)
    assert _retry_after_seconds("5") == 5
    assert _retry_after_seconds("999") == 20
    assert _retry_after_seconds("not-a-delay") is None


def test_cdse_identity_resolution_refreshes_expired_token_and_streams_archive(tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "cdse_username", SecretStr("fixture-user"))
    monkeypatch.setattr(settings, "cdse_password", SecretStr("fixture-password"))
    monkeypatch.setattr(settings, "aquasentinel_max_download_bytes", 1024 * 1024)
    item_name = "S2A_MSIL2A_20260401T053641_N0500_R105_T43PFS_20260401T084300.SAFE"
    item = SimpleNamespace(
        collection_id="sentinel-2-l2a",
        external_item_id="stac-fixture-item",
        acquired_at=datetime(2026, 4, 1, 5, 36, 41, tzinfo=UTC),
        source_metadata={"properties": {"product:identifier": item_name}},
    )
    archive_stream = BytesIO()
    with zipfile.ZipFile(archive_stream, "w") as archive:
        archive.writestr("fixture/manifest.safe", "fixture only")
    archive_bytes = archive_stream.getvalue()
    grants: list[str] = []
    download_calls = 0

    def provider(request: httpx.Request) -> httpx.Response:
        nonlocal download_calls
        if request.url.host == "identity.dataspace.copernicus.eu":
            grant = request.content.decode()
            grants.append("refresh_token" if "grant_type=refresh_token" in grant else "password")
            token = "fresh-token" if "grant_type=refresh_token" in grant else "old-token"
            return httpx.Response(200, json={"access_token": token, "refresh_token": "fixture-refresh", "expires_in": 300})
        if request.url.host == "catalogue.dataspace.copernicus.eu":
            return httpx.Response(200, json={"value": [{"Id": "060882f4-0a34-5f14-8e25-6876e4470b0d", "Name": item_name, "ContentLength": len(archive_bytes), "ContentDate": {"Start": "2026-04-01T05:36:00Z", "End": "2026-04-01T05:37:00Z"}, "Online": True}]})
        if request.url.host == "download.dataspace.copernicus.eu":
            download_calls += 1
            if request.headers.get("authorization") == "Bearer old-token":
                return httpx.Response(401)
            return httpx.Response(200, headers={"Content-Length": str(len(archive_bytes))}, content=archive_bytes)
        raise AssertionError("Unexpected provider host in test fixture")

    client = httpx.Client(transport=httpx.MockTransport(provider), follow_redirects=False)
    try:
        downloader = CdseProductDownloader(client)
        product_uuid = downloader.resolve_product_id(item)
        stored, info = downloader.download(product_uuid, LocalRasterStorage(tmp_path / "storage"))
        assert product_uuid == "060882f4-0a34-5f14-8e25-6876e4470b0d"
        assert grants == ["password", "refresh_token"]
        assert download_calls == 2
        assert stored.size_bytes == len(archive_bytes)
        assert len(stored.sha256) == 64
        assert info["content_type"] == "application/zip"
    finally:
        client.close()


def test_cdse_rejects_untrusted_download_redirect(tmp_path, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "cdse_username", SecretStr("fixture-user"))
    monkeypatch.setattr(settings, "cdse_password", SecretStr("fixture-password"))

    def provider(request: httpx.Request) -> httpx.Response:
        if request.url.host == "identity.dataspace.copernicus.eu":
            return httpx.Response(200, json={"access_token": "fixture-token", "expires_in": 300})
        return httpx.Response(302, headers={"Location": "https://untrusted.invalid/product.zip"})

    client = httpx.Client(transport=httpx.MockTransport(provider), follow_redirects=False)
    try:
        downloader = CdseProductDownloader(client)
        with pytest.raises(DownloadUnavailable, match="non-CDSE"):
            downloader.download("060882f4-0a34-5f14-8e25-6876e4470b0d", LocalRasterStorage(tmp_path / "storage"))
    finally:
        client.close()
