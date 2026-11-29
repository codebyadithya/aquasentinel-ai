from __future__ import annotations

import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "worker"))

from app.models import EnvironmentalDataset, ProcessingJob, User
from app.services.raster_storage import LocalRasterStorage, StoredFile
from worker import runner


def _queued_chirps_job(session_factory, status="downloading"):
    user_id = uuid4()
    job_id = uuid4()
    with session_factory() as session:
        session.add(
            User(
                id=user_id,
                email=f"chirps-{user_id}@example.test",
                full_name="CHIRPS Test Operator",
                password_hash="test-only-hash",
                role="operator",
                is_active=True,
            )
        )
        session.add(
            ProcessingJob(
                id=job_id,
                submitted_by_user_id=user_id,
                environmental_source="chirps-v3-monthly",
                source_period="2020-02",
                processing_type="chirps_monthly_ingest",
                requested_outputs=["precipitation"],
                parameters={},
                aoi_snapshot={"source": "provider_native_global_grid"},
                status=status,
                current_stage=status,
                idempotency_key=uuid4().hex,
                lease_owner=runner.WORKER_ID,
                report={"dataset_class": "satellite_gauge_precipitation_estimate"},
            )
        )
        session.commit()
    return job_id


def _raster_status():
    return {
        "available": True,
        "missing": [],
        "versions": {"numpy": "test", "rasterio": "test", "gdal": "test"},
        "geotiff_readable": True,
        "cog_writable": True,
        "driver_error": None,
    }


def _source_metadata():
    return {
        "source_url": "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/tifs/chirps-v3.0.2020.02.tif",
        "source_product_id": "chirps-v3.0.2020.02",
        "source_version": "3.0",
        "period": "2020-02",
        "native_resolution": "0.05 degree",
        "units": "mm/month",
        "crs": "EPSG:4326",
        "checksum_sha256": "a" * 64,
        "raster": {
            "width": 7200,
            "height": 2400,
            "band_count": 1,
            "transform": [-180, 0.05, 0, 60, 0, -0.05, 0, 0, 1],
            "bounds": [-180, -60, 180, 60],
            "nodata": -9999,
            "dtype": "float32",
        },
    }


def test_missing_raster_capability_blocks_job_without_download(test_database, tmp_path, monkeypatch):
    job_id = _queued_chirps_job(test_database)
    monkeypatch.setattr(runner, "get_session_factory", lambda: test_database)
    monkeypatch.setattr(runner, "storage", LocalRasterStorage(tmp_path / "storage"))
    monkeypatch.setattr(
        runner,
        "raster_dependency_status",
        lambda: {**_raster_status(), "geotiff_readable": False, "missing": ["rasterio/GDAL"]},
    )
    monkeypatch.setattr(runner, "download_chirps_monthly", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("must not download")))

    runner.process_job(job_id)

    with test_database() as session:
        job = session.get(ProcessingJob, job_id)
        assert job.status == "blocked_dependency"
        assert job.error_category == "raster_dependencies_missing"
        assert "rasterio/GDAL" in job.error_detail
        assert session.query(EnvironmentalDataset).count() == 0


def test_invalid_source_marks_job_failed(test_database, tmp_path, monkeypatch):
    job_id = _queued_chirps_job(test_database)
    monkeypatch.setattr(runner, "get_session_factory", lambda: test_database)
    monkeypatch.setattr(runner, "storage", LocalRasterStorage(tmp_path / "storage"))
    monkeypatch.setattr(runner, "raster_dependency_status", _raster_status)

    def invalid_download(*args, **kwargs):
        raise ValueError("CHIRPS response could not be opened and read as a valid GeoTIFF")

    monkeypatch.setattr(runner, "download_chirps_monthly", invalid_download)
    runner.process_job(job_id)

    with test_database() as session:
        job = session.get(ProcessingJob, job_id)
        assert job.status == "failed"
        assert job.error_category == "processing_failed"
        assert session.query(EnvironmentalDataset).count() == 0


def test_success_persists_dataset_and_completes_job(test_database, tmp_path, monkeypatch):
    job_id = _queued_chirps_job(test_database)
    storage = LocalRasterStorage(tmp_path / "storage")
    stored_path = storage.path_for("environmental/chirps-fixture.tif")
    stored_path.parent.mkdir(parents=True, exist_ok=True)
    stored_path.write_bytes(b"test-only-raster-fixture")
    stored = StoredFile("environmental/chirps-fixture.tif", stored_path.stat().st_size, "b" * 64)
    metadata = _source_metadata()
    monkeypatch.setattr(runner, "get_session_factory", lambda: test_database)
    monkeypatch.setattr(runner, "storage", storage)
    monkeypatch.setattr(runner, "raster_dependency_status", _raster_status)
    monkeypatch.setattr(runner, "download_chirps_monthly", lambda *args, **kwargs: (stored, metadata))

    runner.process_job(job_id)

    with test_database() as session:
        job = session.get(ProcessingJob, job_id)
        dataset = session.query(EnvironmentalDataset).one()
        assert job.status == "succeeded"
        assert job.progress_percent == 100
        assert job.download_storage_key == dataset.storage_key == stored.storage_key
        assert job.report["environmental_dataset_id"] == str(dataset.id)
        assert dataset.source_version == "3.0"
        assert dataset.acquisition_period == "2020-02"
        assert dataset.units == "mm/month"
        assert dataset.dataset_metadata["raster"]["width"] == 7200
        assert dataset.dataset_metadata["data_class"] == "satellite_gauge_estimate"
