from __future__ import annotations

import logging
import os
import socket
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from geoalchemy2.elements import WKTElement
from shapely.geometry import MultiPolygon, box, shape

from app.core.config import settings
from app.database.session import get_session_factory
from app.models import ProcessingJob, RasterAsset, SatelliteCatalogItem
from app.services.processing_queue import TERMINAL_STATUSES, claim_next_job, transition_job
from app.services.raster_storage import LocalRasterStorage
from worker.cdse_download import CdseProductDownloader, DownloadUnavailable
from worker.chirps import download_chirps_monthly, persist_chirps_dataset
from worker.dependencies import raster_dependency_status
from worker.sentinel1 import SnapUnavailable, run_s1_grd
from worker.sentinel2 import process_safe_product
from worker.storage import UnsafeArchiveError, extract_zip_safely, remove_tree

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("aquasentinel.worker")
storage = LocalRasterStorage()
WORKER_ID = settings.processing_worker_id or f"{socket.gethostname()}-{os.getpid()}"


class JobCancelled(Exception):
    pass


def _lease_heartbeat(job_id: UUID, stop: threading.Event, cancelled: threading.Event) -> None:
    from datetime import timedelta

    interval = max(5, settings.processing_worker_lease_seconds // 3)
    while not stop.wait(interval):
        with get_session_factory()() as session:
            job = session.get(ProcessingJob, job_id)
            if job is None or job.lease_owner != WORKER_ID or job.status in TERMINAL_STATUSES:
                return
            if job.cancellation_requested_at:
                cancelled.set()
            now = datetime.now(UTC)
            job.last_heartbeat_at = now
            job.lease_expires_at = now + timedelta(seconds=settings.processing_worker_lease_seconds)
            session.commit()


def _block(session, job: ProcessingJob, category: str, message: str) -> None:
    transition_job(job, "blocked_dependency", stage="blocked_dependency")
    job.error_category = category
    job.error_detail = message
    job.report = {**(job.report or {}), "dependency_status": "blocked", "blocked_reason": category}
    session.commit()
    logger.info("Processing job %s blocked (%s)", job.id, category)


def _stage(session, job: ProcessingJob, status: str, progress: int) -> None:
    transition_job(job, status, progress=progress, stage=status)
    job.last_heartbeat_at = datetime.now(UTC)
    from datetime import timedelta

    job.lease_expires_at = datetime.now(UTC) + timedelta(seconds=settings.processing_worker_lease_seconds)
    session.commit()
    session.refresh(job)


def _download_progress(session, job: ProcessingJob, percent: int, previous: list[int]) -> None:
    session.refresh(job, attribute_names=["cancellation_requested_at"])
    if job.cancellation_requested_at:
        raise JobCancelled("Processing cancellation was requested")
    bounded_percent = min(9, max(0, int(percent * 0.1)))
    if bounded_percent <= previous[0] or bounded_percent - previous[0] < 1:
        return
    previous[0] = bounded_percent
    job.progress_percent = bounded_percent
    job.current_stage = "downloading"
    job.last_heartbeat_at = datetime.now(UTC)
    from datetime import timedelta

    job.lease_expires_at = datetime.now(UTC) + timedelta(seconds=settings.processing_worker_lease_seconds)
    session.commit()


def _aoi_geometry(job: ProcessingJob):
    raw = (job.aoi_snapshot or {}).get("geometry")
    if not isinstance(raw, dict):
        raise ValueError("Processing job is missing its persisted AOI geometry")
    geometry = shape(raw)
    if geometry.is_empty or not geometry.is_valid:
        raise ValueError("Processing job AOI is invalid")
    return geometry


def _insert_raster_asset(session, job: ProcessingJob, product: SatelliteCatalogItem, record: dict, promoted_keys: list[str]) -> RasterAsset:
    final_key = storage.new_key("rasters", ".tif")
    stored = storage.promote(record["path"], final_key)
    promoted_keys.append(stored.storage_key)
    profile = record["profile"]
    bounds = record.get("bounds")
    footprint = record.get("footprint")
    if footprint is None and bounds is not None:
        from rasterio.warp import transform_geom

        footprint = transform_geom(profile["crs"], "EPSG:4326", box(*bounds).__geo_interface__, precision=7)
    if footprint and footprint.get("type") == "Polygon":
        footprint = MultiPolygon([shape(footprint)]).__geo_interface__
    footprint_value = WKTElement(shape(footprint).wkt, srid=4326) if footprint else None
    source_properties = (product.source_metadata or {}).get("properties", {})
    asset = RasterAsset(
        processing_job_id=job.id,
        source_catalogue_product_id=product.id,
        dataset_type="spectral_index" if record["indicator_id"] in {"ndwi", "mndwi", "ndvi"} else "sar_backscatter",
        indicator_id=record["indicator_id"],
        asset_role="derived_indicator",
        file_format="COG",
        storage_key=stored.storage_key,
        checksum_sha256=stored.sha256,
        file_size_bytes=stored.size_bytes,
        crs_epsg=record.get("crs_epsg"),
        resolution_x=abs(record.get("resolution", (None, None))[0]) if record.get("resolution") else None,
        resolution_y=abs(record.get("resolution", (None, None))[1]) if record.get("resolution") else None,
        bbox=record.get("bbox_wgs84"),
        footprint=footprint_value,
        nodata_value=profile.get("nodata"),
        band_metadata=record.get("band_metadata", [{"name": record["indicator_id"], "units": record.get("units", "dimensionless")}]),
        statistics=record.get("statistics", {}),
        quality_metadata=record.get("quality_metadata", {}),
        processing_software=record.get("software", {}),
        processing_parameters=record.get("parameters", {}),
        provenance={"provider": product.provider, "collection_id": product.collection_id, "stac_item_id": product.external_item_id, "acquired_at": source_properties.get("datetime"), "aoi_source": job.aoi_snapshot.get("source"), "aoi_verification_status": job.aoi_snapshot.get("verification_status"), "job_id": str(job.id)},
    )
    session.add(asset)
    return asset


def _process_s1(input_path: Path, output_dir: Path, job: ProcessingJob) -> list[dict]:
    try:
        import rasterio
        import numpy as np
        from rasterio.shutil import copy as copy_raster
    except ImportError as exc:
        raise SnapUnavailable("Rasterio and NumPy are required for Sentinel-1 output publication") from exc
    graph_output = output_dir / "snap_sigma0.tif"
    graph_file = output_dir / "snap_graph.xml"
    report = run_s1_grd(settings.snap_gpt_path, input_path, graph_output, graph_file, speckle_filter=bool(job.parameters.get("speckle_filter", False)), dem_name=settings.snap_dem_name)
    records = []
    with rasterio.open(graph_output) as source:
        descriptions = [description or "" for description in source.descriptions]
        indexes = {}
        for requested in job.requested_outputs:
            polarization = requested[:2].upper()
            matches = [index for index, description in enumerate(descriptions, 1) if polarization in description.upper() and "SIGMA0" in description.upper()]
            if len(matches) != 1:
                raise ValueError(f"SNAP output did not provide a unique calibrated Sigma0 {polarization} band")
            indexes[requested] = matches[0]
        from rasterio.mask import mask as mask_raster
        from rasterio.warp import transform_bounds
        from pyproj import Transformer
        from shapely.ops import transform as transform_geometry

        projected_aoi = transform_geometry(Transformer.from_crs("EPSG:4326", source.crs, always_xy=True).transform, shape(job.aoi_snapshot["geometry"]))
        for requested, index in indexes.items():
            profile = source.profile.copy()
            try:
                source_array, cropped_transform = mask_raster(source, [projected_aoi.__geo_interface__], crop=True, indexes=index, filled=False)
            except ValueError as exc:
                raise ValueError("Selected AOI does not intersect the calibrated Sentinel-1 output") from exc
            if source_array.ndim == 3:
                source_array = source_array[0]
            linear = source_array.filled(0).astype(np.float32)
            valid = (~source_array.mask) & np.isfinite(linear) & (linear > 0)
            db = np.full(linear.shape, -9999.0, dtype=np.float32)
            db[valid] = 10 * np.log10(linear[valid])
            profile.update(count=1, height=db.shape[0], width=db.shape[1], transform=cropped_transform, driver="GTiff", dtype="float32", nodata=-9999.0)
            temp_tif = output_dir / f"{requested}-linear.tif"
            with rasterio.open(temp_tif, "w", **profile) as destination:
                destination.write(db, 1)
                destination.set_band_description(1, f"{requested} Sigma0 dB")
            cog_path = output_dir / f"{requested}.tif"
            copy_raster(temp_tif, cog_path, driver="COG", compress="DEFLATE", blocksize=512)
            with rasterio.open(cog_path) as check:
                if check.tags(ns="IMAGE_STRUCTURE").get("LAYOUT") != "COG":
                    raise ValueError("GDAL did not validate generated Sentinel-1 COG")
                array = check.read(1, masked=True)
                valid_values = array.compressed()
                stats = {"valid_pixel_count": int(valid_values.size), "minimum": float(valid_values.min()) if valid_values.size else None, "maximum": float(valid_values.max()) if valid_values.size else None}
                bounds = list(check.bounds)
                resolution = check.res
                crs = check.crs
            wgs84_bounds = list(transform_bounds(crs, "EPSG:4326", *bounds, densify_pts=21))
            safe_report = {key: value for key, value in report.items() if key != "graph_path"}
            records.append({"indicator_id": requested, "path": cog_path, "profile": profile, "bounds": bounds, "bbox_wgs84": wgs84_bounds, "resolution": resolution, "crs_epsg": crs.to_epsg() if crs else None, "statistics": stats, "quality_metadata": {"invalid_non_positive_backscatter_masked": True, "coefficient": "Sigma0", "units": "dB", "speckle_filter": report["speckle_filter"]}, "software": safe_report, "parameters": {"orbit_file_correction": True, "thermal_noise_removal": True, "grd_border_noise_removal": True, "terrain_correction": True}})
    return records


def process_job(job_id: UUID) -> None:
    session_factory = get_session_factory()
    session = session_factory()
    staging_root: Path | None = None
    stop_heartbeat = threading.Event()
    cancellation = threading.Event()
    promoted_keys: list[str] = []
    heartbeat_thread = threading.Thread(target=_lease_heartbeat, args=(job_id, stop_heartbeat, cancellation), daemon=True)
    heartbeat_thread.start()
    try:
        job = session.get(ProcessingJob, job_id)
        if job is None or job.lease_owner != WORKER_ID:
            return
        if job.processing_type == "chirps_monthly_ingest":
            raster_status = raster_dependency_status()
            if not raster_status["geotiff_readable"]:
                missing = ", ".join(raster_status["missing"]) or "GDAL GTiff driver"
                _block(session, job, "raster_dependencies_missing", f"Worker cannot read GeoTIFFs; unavailable: {missing}")
                return
            year, month = map(int, (job.source_period or "").split("-", 1))
            previous = [0]
            stored, metadata = download_chirps_monthly(year, month, storage, progress=lambda percent: _download_progress(session, job, percent, previous))
            promoted_keys.append(stored.storage_key)
            _stage(session, job, "validating", 80)
            if job.cancellation_requested_at or cancellation.is_set():
                transition_job(job, "cancelled", stage="cancelled")
                session.commit()
                return
            _stage(session, job, "publishing", 95)
            dataset = persist_chirps_dataset(session, job, stored, metadata)
            promoted_keys.clear()
            logger.info("CHIRPS ingestion job %s completed with environmental dataset %s", job.id, dataset.id)
            return
        product = session.get(SatelliteCatalogItem, job.catalogue_product_id)
        if product is None:
            transition_job(job, "failed", stage="failed")
            job.error_category = "catalogue_product_missing"
            job.error_detail = "Linked catalogue item is unavailable"
            session.commit()
            return
        if not settings.cdse_username or not settings.cdse_password:
            _block(session, job, "cdse_credentials_missing", "Configure CDSE_USERNAME and CDSE_PASSWORD to download selected products")
            return
        if job.processing_type == "sentinel1_grd_backscatter":
            try:
                from worker.sentinel1 import resolve_gpt

                resolve_gpt(settings.snap_gpt_path)
            except SnapUnavailable:
                _block(session, job, "snap_gpt_unavailable", "Install ESA SNAP and configure SNAP_GPT_PATH to process Sentinel-1 GRD")
                return
        raster_status = raster_dependency_status()
        if not raster_status["geotiff_readable"] or not raster_status["cog_writable"]:
            missing = ", ".join(raster_status["missing"])
            if not raster_status["cog_writable"]:
                missing = ", ".join(filter(None, [missing, "GDAL COG driver"]))
            _block(session, job, "raster_dependencies_missing", f"Worker cannot process/publish rasters; unavailable: {missing}")
            return
        downloader = CdseProductDownloader()
        try:
            odata_id = downloader.resolve_product_id(product)
            previous = [0]
            stored_archive, download_info = downloader.download(odata_id, storage, progress=lambda percent: _download_progress(session, job, percent, previous))
        except DownloadUnavailable as exc:
            if exc.category in {"provider_not_configured", "provider_authentication_failed", "unsupported_collection"}:
                _block(session, job, exc.category, str(exc))
                return
            transition_job(job, "failed", stage="failed")
            job.error_category = exc.category
            job.error_detail = str(exc)
            session.commit()
            return
        session.refresh(job, attribute_names=["cancellation_requested_at"])
        if job.cancellation_requested_at or cancellation.is_set():
            storage.path_for(stored_archive.storage_key).unlink(missing_ok=True)
            transition_job(job, "cancelled", stage="cancelled")
            session.commit()
            return
        job.download_storage_key = stored_archive.storage_key
        session.commit()
        _stage(session, job, "validating", 10)
        staging_root = storage.path_for(storage.new_key("staging", ".bin")).parent / f"job-{job.id.hex}"
        staging_root.mkdir(parents=True, exist_ok=False)
        archive = storage.path_for(stored_archive.storage_key)
        try:
            extracted = extract_zip_safely(archive, staging_root / "unpacked")
        except (UnsafeArchiveError, OSError, ValueError) as exc:
            transition_job(job, "failed", stage="failed")
            job.error_category = "unsafe_or_invalid_archive"
            job.error_detail = str(exc)
            session.commit()
            return
        session.refresh(job, attribute_names=["cancellation_requested_at"])
        if job.cancellation_requested_at or cancellation.is_set():
            transition_job(job, "cancelled", stage="cancelled")
            session.commit()
            return
        if job.processing_type == "sentinel2_l2a_indices":
            _stage(session, job, "preprocessing", 25)
            safe_candidates = [path for path in (staging_root / "unpacked").rglob("MTD_MSIL2A.xml")]
            if len(safe_candidates) != 1:
                raise ValueError("Downloaded product did not contain exactly one Sentinel-2 L2A SAFE metadata file")
            output_dir = staging_root / "outputs"
            records = process_safe_product(safe_candidates[0].parent, job.aoi_snapshot["geometry"], job.requested_outputs, output_dir)
        else:
            _stage(session, job, "preprocessing", 25)
            manifests = [path for path in extracted if path.name.lower() == "manifest.safe"]
            safe_root = manifests[0] if len(manifests) == 1 else staging_root / "unpacked"
            output_dir = staging_root / "outputs"
            output_dir.mkdir(parents=True, exist_ok=True)
            records = _process_s1(safe_root, output_dir, job)
        session.refresh(job, attribute_names=["cancellation_requested_at"])
        if job.cancellation_requested_at or cancellation.is_set():
            transition_job(job, "cancelled", stage="cancelled")
            session.commit()
            return
        _stage(session, job, "calculating", 70)
        _stage(session, job, "publishing", 90)
        for record in records:
            _insert_raster_asset(session, job, product, record, promoted_keys)
        job.report = {**(job.report or {}), "download": {"sha256": stored_archive.sha256, "size_bytes": stored_archive.size_bytes, "downloaded_at": download_info["downloaded_at"]}, "outputs": [{"indicator_id": record["indicator_id"], "statistics": record.get("statistics"), "quality": record.get("quality_metadata")} for record in records]}
        transition_job(job, "succeeded", progress=100, stage="succeeded")
        session.commit()
        promoted_keys.clear()
        logger.info("Processing job %s completed with %s outputs", job.id, len(records))
    except JobCancelled:
        session.rollback()
        job = session.get(ProcessingJob, job_id)
        if job and job.status not in TERMINAL_STATUSES:
            transition_job(job, "cancelled", stage="cancelled")
            session.commit()
        for storage_key in promoted_keys:
            try:
                storage.path_for(storage_key).unlink(missing_ok=True)
            except ValueError:
                logger.error("Could not safely remove failed publication for job %s", job_id)
    except Exception as exc:
        session.rollback()
        job = session.get(ProcessingJob, job_id)
        if job and job.status not in TERMINAL_STATUSES:
            transition_job(job, "failed", stage="failed")
            job.error_category = "processing_failed"
            job.error_detail = "Processing failed. Inspect worker logs using the job identifier for operational details."
            session.commit()
        logger.error("Processing job failed (%s): %s", job_id, type(exc).__name__)
    finally:
        stop_heartbeat.set()
        heartbeat_thread.join(timeout=2)
        if staging_root:
            remove_tree(staging_root)
        session.close()


def run_worker() -> None:
    raster_status = raster_dependency_status()
    logger.info(
        "Raster worker started (%s); raster=%s versions=%s missing=%s COG=%s",
        WORKER_ID,
        "available" if raster_status["geotiff_readable"] else "blocked",
        raster_status["versions"],
        raster_status["missing"],
        raster_status["cog_writable"],
    )
    while True:
        with get_session_factory()() as session:
            job = claim_next_job(session, WORKER_ID)
            job_id = job.id if job else None
        if job_id:
            process_job(job_id)
        else:
            time.sleep(settings.processing_worker_poll_seconds)


if __name__ == "__main__":
    run_worker()
