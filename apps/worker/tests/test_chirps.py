from __future__ import annotations

import importlib

import httpx
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from rasterio.windows import Window

from app.core.config import settings
from app.services.raster_storage import LocalRasterStorage
from worker import dependencies
from worker.chirps import download_chirps_monthly, inspect_chirps_geotiff


def _global_chirps_tiff(path):
    profile = {
        "driver": "GTiff",
        "width": 7200,
        "height": 2400,
        "count": 1,
        "dtype": "float32",
        "crs": "EPSG:4326",
        "transform": from_origin(-180, 60, 0.05, 0.05),
        "nodata": -9999.0,
        "compress": "DEFLATE",
        "tiled": True,
        "blockxsize": 256,
        "blockysize": 256,
    }
    with rasterio.open(path, "w", **profile) as dataset:
        dataset.write(
            np.array([[12.5]], dtype=np.float32),
            1,
            window=Window(profile["width"] // 2, profile["height"] // 2, 1, 1),
        )
        dataset.set_band_description(1, "precipitation")


def _invalid_crs_tiff(path):
    profile = {
        "driver": "GTiff",
        "width": 2,
        "height": 2,
        "count": 1,
        "dtype": "float32",
        "crs": "EPSG:3857",
        "transform": from_origin(-180, 60, 0.05, 0.05),
        "nodata": -9999.0,
    }
    with rasterio.open(path, "w", **profile) as dataset:
        dataset.write(np.array([[12.5, 12.5], [12.5, 12.5]], dtype=np.float32), 1)


def test_raster_dependency_detection_reports_gdal_drivers():
    status = dependencies.raster_dependency_status()
    assert status["available"] is True
    assert status["geotiff_readable"] is True
    assert status["cog_writable"] is True
    assert status["versions"]["rasterio"]
    assert status["versions"]["gdal"]


def test_raster_dependency_detection_reports_missing_numpy(monkeypatch):
    original = importlib.import_module

    def importer(name):
        if name == "numpy":
            raise ImportError("fixture: missing numpy")
        return original(name)

    monkeypatch.setattr(dependencies.importlib, "import_module", importer)
    status = dependencies.raster_dependency_status()
    assert status["available"] is False
    assert status["geotiff_readable"] is True
    assert status["missing"] == ["numpy"]


def test_chirps_geotiff_metadata_and_source_download(tmp_path, monkeypatch):
    source = tmp_path / "source.tif"
    _global_chirps_tiff(source)
    content = source.read_bytes()
    inspected = inspect_chirps_geotiff(source)
    assert inspected["crs"] == "EPSG:4326"
    assert inspected["width"] == 7200 and inspected["height"] == 2400
    assert inspected["band_count"] == 1
    assert inspected["nodata"] == -9999.0
    assert inspected["pixel_size_degrees"] == [0.05, 0.05]
    assert inspected["sample_valid_pixel_count"] > 0

    monkeypatch.setattr(settings, "aquasentinel_max_download_bytes", len(content) + 1)
    request_url = "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/tifs/chirps-v3.0.2020.02.tif"
    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                headers={"Content-Length": str(len(content))},
                content=content,
            )
        )
    )
    try:
        stored, metadata = download_chirps_monthly(
            2020,
            2,
            LocalRasterStorage(tmp_path / "storage"),
            client=client,
        )
    finally:
        client.close()
    assert stored.size_bytes == len(content)
    assert metadata["source_url"] == request_url
    assert metadata["source_product_id"] == "chirps-v3.0.2020.02"
    assert metadata["units"] == "mm/month"
    assert metadata["raster"]["bounds"] == [-180.0, -60.0, 180.0, 60.0]


def test_chirps_rejects_non_tiff_and_wrong_crs(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "aquasentinel_max_download_bytes", 10_000_000)
    invalid = tmp_path / "invalid.tif"
    _invalid_crs_tiff(invalid)
    invalid_bytes = invalid.read_bytes()

    for payload, message in ((b"II*\x00not a tiff", "GeoTIFF"), (invalid_bytes, "EPSG:4326")):
        client = httpx.Client(
            transport=httpx.MockTransport(
                lambda request, body=payload: httpx.Response(200, content=body)
            )
        )
        try:
            with pytest.raises(ValueError, match=message):
                download_chirps_monthly(
                    2020,
                    2,
                    LocalRasterStorage(tmp_path / f"storage-{len(payload)}"),
                    client=client,
                )
        finally:
            client.close()


def test_content_length_mismatch_fails_without_publishing(tmp_path):
    client = httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                headers={"Content-Length": "40"},
                content=b"II*\x00short",
            )
        )
    )
    storage = LocalRasterStorage(tmp_path / "storage")
    try:
        with pytest.raises(RuntimeError, match="Content-Length"):
            download_chirps_monthly(2020, 2, storage, client=client)
        assert list((storage.root / "environmental").glob("*.tif")) == []
    finally:
        client.close()
