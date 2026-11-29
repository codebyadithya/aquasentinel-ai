from __future__ import annotations

import hashlib
import math
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable

import httpx

from app.core.config import settings
from app.services.raster_storage import LocalRasterStorage, StoredFile

CHIRPS_MONTHLY_NAME = re.compile(r"^chirps-v3\.0\.(?:19(?:8[1-9]|9[0-9])|20[0-9]{2})\.(0[1-9]|1[0-2])\.tif$")
CHIRPS_PIXEL_DEGREES = 0.05


def chirps_monthly_url(year: int, month: int) -> str:
    if not 1981 <= year <= datetime.now().year or not 1 <= month <= 12:
        raise ValueError("CHIRPS monthly request is outside the available date range")
    filename = f"chirps-v3.0.{year}.{month:02d}.tif"
    if not CHIRPS_MONTHLY_NAME.fullmatch(filename):
        raise ValueError("Invalid CHIRPS product period")
    return f"{settings.chirps_base_url}monthly/global/tifs/{filename}"


def inspect_chirps_geotiff(path: Path) -> dict:
    """Validate the native global CHIRPS v3 monthly grid without loading it whole."""
    try:
        import numpy as np
        import rasterio
        from rasterio.windows import Window
    except ImportError as exc:
        raise RuntimeError("Rasterio, GDAL and NumPy are required to validate CHIRPS data") from exc

    try:
        with rasterio.open(path) as dataset:
            if not dataset.crs or dataset.crs.to_epsg() != 4326 or dataset.count != 1:
                raise ValueError("CHIRPS GeoTIFF must contain one band in EPSG:4326")
            if dataset.width <= 0 or dataset.height <= 0 or dataset.width * dataset.height > 20_000_000:
                raise ValueError("CHIRPS GeoTIFF dimensions are invalid or exceed the global-grid limit")
            transform = dataset.transform
            if (
                abs(transform.a - CHIRPS_PIXEL_DEGREES) > 0.001
                or abs(transform.e + CHIRPS_PIXEL_DEGREES) > 0.001
                or abs(transform.b) > 1e-10
                or abs(transform.d) > 1e-10
            ):
                raise ValueError("CHIRPS GeoTIFF must use a north-up 0.05-degree grid")
            bounds = dataset.bounds
            tolerance = CHIRPS_PIXEL_DEGREES + 0.001
            if (
                bounds.left < -180.001
                or bounds.right > 180.001
                or bounds.bottom < -60.001
                or bounds.top > 60.001
                or abs(bounds.left + 180) > tolerance
                or abs(bounds.right - 180) > tolerance
                or abs(bounds.bottom + 60) > tolerance
                or abs(bounds.top - 60) > tolerance
            ):
                raise ValueError("CHIRPS GeoTIFF does not cover the documented 180W–180E, 60S–60N extent")
            nodata = dataset.nodata
            if nodata is not None and not math.isfinite(float(nodata)):
                raise ValueError("CHIRPS GeoTIFF has a non-finite NoData value")

            # Read a bounded sample to force GDAL to decode pixels and check that
            # the payload is a usable raster rather than only a TIFF header.
            sample = dataset.read(
                1,
                window=Window(dataset.width // 2, dataset.height // 2, 1, 1),
                masked=True,
            )
            valid = np.asarray(sample.compressed())
            if valid.size == 0 or not np.isfinite(valid).all():
                raise ValueError("CHIRPS GeoTIFF contains no readable finite sample pixels")
            return {
                "crs": dataset.crs.to_string(),
                "width": dataset.width,
                "height": dataset.height,
                "band_count": dataset.count,
                "transform": list(transform),
                "bounds": [bounds.left, bounds.bottom, bounds.right, bounds.top],
                "nodata": float(nodata) if nodata is not None else None,
                "dtype": dataset.dtypes[0],
                "band_description": dataset.descriptions[0],
                "sample_valid_pixel_count": int(valid.size),
                "pixel_size_degrees": [abs(transform.a), abs(transform.e)],
            }
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("CHIRPS response could not be opened and read as a valid GeoTIFF") from exc


def persist_chirps_dataset(session, job, stored: StoredFile, metadata: dict):
    """Persist one validated source raster and complete the associated job."""
    from app.models import EnvironmentalDataset
    from app.services.processing_queue import transition_job

    dataset = EnvironmentalDataset(
        dataset_type="precipitation_monthly",
        name=f"CHIRPS v3 monthly precipitation {job.source_period}",
        source_name="Climate Hazards Center, UC Santa Barbara",
        source_url=metadata["source_url"],
        source_version="3.0",
        licence="CHC-published CHIRPS data; cite the source and review the current CHC terms",
        source_accessed_at=datetime.now(UTC),
        acquisition_period=job.source_period,
        native_resolution="0.05 degree (~5 km; latitude-dependent)",
        crs=metadata["crs"],
        units=metadata["units"],
        storage_key=stored.storage_key,
        checksum_sha256=stored.sha256,
        dataset_metadata={
            **metadata,
            "spatial_interpretation": "native global grid; not upsampled",
            "data_class": "satellite_gauge_estimate",
        },
    )
    session.add(dataset)
    session.flush()
    job.download_storage_key = stored.storage_key
    job.report = {
        **(job.report or {}),
        "source": metadata,
        "checksum_sha256": stored.sha256,
        "file_size_bytes": stored.size_bytes,
        "environmental_dataset_id": str(dataset.id),
    }
    transition_job(job, "succeeded", progress=100, stage="succeeded")
    session.commit()
    session.refresh(dataset)
    return dataset


def download_chirps_monthly(year: int, month: int, storage: LocalRasterStorage, *, client: httpx.Client | None = None, progress: Callable[[int], None] | None = None) -> tuple[StoredFile, dict]:
    url = chirps_monthly_url(year, month)
    own_client = client is None
    client = client or httpx.Client(timeout=httpx.Timeout(90, connect=15), follow_redirects=False)
    temporary = storage.stage_path(".tif")
    digest = hashlib.sha256()
    size = 0
    signature = bytearray()
    declared = None
    try:
        with client.stream("GET", url, headers={"Accept": "image/tiff, application/octet-stream"}) as response:
            final_url = str(response.url)
            if response.status_code != 200:
                raise RuntimeError(f"CHIRPS source returned HTTP {response.status_code}")
            if not final_url.startswith("https://data.chc.ucsb.edu/"):
                raise RuntimeError("CHIRPS source redirected outside the official data host")
            content_length = response.headers.get("content-length")
            if content_length and content_length.isdigit() and int(content_length) > settings.aquasentinel_max_download_bytes:
                raise RuntimeError("CHIRPS raster exceeds configured download limit")
            declared = int(content_length) if content_length and content_length.isdigit() else None
            with temporary.open("xb") as output:
                for chunk in response.iter_bytes(1024 * 1024):
                    size += len(chunk)
                    if size > settings.aquasentinel_max_download_bytes:
                        raise RuntimeError("CHIRPS raster exceeded configured download limit")
                    if len(signature) < 4:
                        signature.extend(chunk[: 4 - len(signature)])
                    digest.update(chunk)
                    output.write(chunk)
                    if progress and declared:
                        progress(min(99, int(size * 100 / declared)))
        if declared is not None and size != declared:
            raise RuntimeError("CHIRPS response length does not match its Content-Length")
        if bytes(signature) not in {b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+"}:
            raise RuntimeError("CHIRPS response is not a GeoTIFF")
        raster_metadata = inspect_chirps_geotiff(temporary)
        key = storage.new_key("environmental", ".tif")
        stored = storage.promote(temporary, key)
        return stored, {"source_url": url, "source_product_id": f"chirps-v3.0.{year:04d}.{month:02d}", "source_version": "3.0", "period": f"{year:04d}-{month:02d}", "native_resolution": "0.05 degree", "units": "mm/month", "crs": "EPSG:4326", "checksum_sha256": digest.hexdigest(), "raster": raster_metadata}
    except httpx.TimeoutException as exc:
        raise RuntimeError("CHIRPS download timed out") from exc
    except httpx.HTTPError as exc:
        raise RuntimeError("CHIRPS download failed due to a network error") from exc
    finally:
        temporary.unlink(missing_ok=True)
        if own_client:
            client.close()
