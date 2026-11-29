from __future__ import annotations

import hashlib
import json
import logging
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from shapely.geometry import box, shape
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import SessionDep, require_roles
from app.core.config import settings
from app.models import EnvironmentalDataset, ProcessingJob, RasterAsset, SatelliteCatalogItem, SatelliteCatalogSearch, SatelliteCatalogSearchResult, User
from app.schemas.processing import ChirpsMonthlyImportIn, EnvironmentalDatasetOut, IndicatorOut, ProcessingJobCreate, ProcessingJobOut, RasterAssetOut
from app.security.sessions import require_csrf
from app.services.raster_storage import LocalRasterStorage
from app.services.indicator_catalog import INDICATORS

logger = logging.getLogger(__name__)
router = APIRouter(tags=["raster processing"])
ReaderDep = Annotated[User | None, Depends(require_roles("admin", "operator", "viewer"))]
SubmitterDep = Annotated[User | None, Depends(require_roles("admin", "operator"))]
storage = LocalRasterStorage()


def _require_user(user: User | None) -> User:
    if user is None:
        raise HTTPException(status_code=401, detail="Human application session required")
    return user


def _job_out(job: ProcessingJob) -> dict:
    return ProcessingJobOut.model_validate(job).model_dump(mode="json")


def _raster_out(asset: RasterAsset) -> dict:
    return RasterAssetOut.model_validate({key: getattr(asset, key) for key in RasterAssetOut.model_fields if hasattr(asset, key)}).model_dump(mode="json")


def _area_from_search(snapshot: dict) -> tuple[dict, str]:
    if isinstance(snapshot.get("geometry"), dict):
        return snapshot["geometry"], str(snapshot.get("verification_status") or snapshot.get("crs") or "temporary_geometry")
    if isinstance(snapshot.get("bbox"), list) and len(snapshot["bbox"]) == 4:
        return box(*snapshot["bbox"]).__geo_interface__, "temporary_viewport"
    raise HTTPException(status_code=409, detail="The saved catalogue search does not contain a usable AOI snapshot")


def _area_envelope_km2(geometry) -> float:
    west, south, east, north = geometry.bounds
    radius = 6371.0088
    width = radius * math.radians(east - west) * math.cos(math.radians((south + north) / 2))
    height = radius * math.radians(north - south)
    return abs(width * height)


def _validate_product_intersection(session, product: SatelliteCatalogItem, aoi: dict) -> None:
    footprint_json = session.scalar(select(func.ST_AsGeoJSON(SatelliteCatalogItem.footprint)).where(SatelliteCatalogItem.id == product.id))
    footprint = shape(json.loads(footprint_json)) if footprint_json else box(*product.bbox) if product.bbox and len(product.bbox) == 4 else None
    if footprint is None or footprint.is_empty or not footprint.is_valid:
        raise HTTPException(status_code=409, detail="Selected catalogue product has no valid spatial footprint")
    if not footprint.intersects(shape(aoi)):
        raise HTTPException(status_code=422, detail="Selected AOI does not intersect the product footprint")


@router.get("/api/v1/indicators", response_model=list[IndicatorOut])
def list_indicators(user: ReaderDep):
    _require_user(user)
    values = [IndicatorOut(indicator_id=d.indicator_id, name=d.name, description=d.description, formula=d.formula, input_bands=list(d.input_bands), units=d.units, native_input_resolutions_m={b: (20 if b == "B11" else 10) for b in d.input_bands}, output_resolution_m=20 if d.indicator_id == "mndwi" else 10, valid_range=list(d.valid_range) if d.valid_range else None, limitations=d.limitations) for d in INDICATORS.values()]
    values.extend([
        IndicatorOut(indicator_id="vv_backscatter", name="Sentinel-1 VV Sigma0", description="Calibrated VV radar backscatter", formula="10 × log10(linear Sigma0)", input_bands=["VV"], units="dB", native_input_resolutions_m={"VV": 10}, output_resolution_m=10, valid_range=None, limitations="Surface radar response; not salinity or intrusion evidence."),
        IndicatorOut(indicator_id="vh_backscatter", name="Sentinel-1 VH Sigma0", description="Calibrated VH radar backscatter", formula="10 × log10(linear Sigma0)", input_bands=["VH"], units="dB", native_input_resolutions_m={"VH": 10}, output_resolution_m=10, valid_range=None, limitations="Surface radar response; not salinity or intrusion evidence."),
        IndicatorOut(indicator_id="elevation", name="Copernicus DEM GLO-90 elevation", description="Digital surface model elevation context", formula=None, input_bands=["Copernicus DEM GLO-90"], units="metres; vertical reference source-dependent", native_input_resolutions_m={"DEM": 90}, output_resolution_m=90, valid_range=None, limitations="DSM includes buildings/vegetation; not bare earth, groundwater level, or a hazard prediction."),
        IndicatorOut(indicator_id="slope", name="Terrain slope", description="Terrain gradient derived from a sourced elevation raster", formula="arctan(sqrt((dz/dx)^2 + (dz/dy)^2))", input_bands=["elevation"], units="degrees", native_input_resolutions_m={"elevation": 90}, output_resolution_m=90, valid_range=[0, 90], limitations="Array calculation helper exists; no real DEM slope job is currently published."),
        IndicatorOut(indicator_id="precipitation", name="CHIRPS v3 rainfall context", description="Satellite/gauge gridded precipitation estimate", formula="sum of selected published period rasters", input_bands=["CHIRPS v3"], units="mm per source aggregation period", native_input_resolutions_m={"CHIRPS": 5000}, output_resolution_m=None, valid_range=None, limitations="Retain native 0.05-degree grid; not an AquaSentinel point rain gauge."),
    ])
    return [value.model_dump(mode="json") for value in values]


@router.post("/api/v1/processing/jobs", response_model=ProcessingJobOut, status_code=202)
def submit_job(payload: ProcessingJobCreate, request: Request, session: SessionDep, user: SubmitterDep):
    require_csrf(request)
    user = _require_user(user)
    search = session.scalar(select(SatelliteCatalogSearch).where(SatelliteCatalogSearch.id == payload.search_id, SatelliteCatalogSearch.user_id == user.id, SatelliteCatalogSearch.search_status == "succeeded"))
    if search is None:
        raise HTTPException(status_code=404, detail="Completed satellite search not found")
    product = session.scalar(select(SatelliteCatalogItem).join(SatelliteCatalogSearchResult, SatelliteCatalogSearchResult.product_id == SatelliteCatalogItem.id).where(SatelliteCatalogSearchResult.search_id == search.id, SatelliteCatalogItem.id == payload.product_id))
    if product is None:
        raise HTTPException(status_code=404, detail="Product is not part of the selected search")
    if product.collection_id == "sentinel-2-l2a" and set(payload.requested_outputs) <= set(INDICATORS):
        processing_type = "sentinel2_l2a_indices"
    elif product.collection_id == "sentinel-1-grd" and set(payload.requested_outputs) <= {"vv_backscatter", "vh_backscatter"}:
        processing_type = "sentinel1_grd_backscatter"
    else:
        raise HTTPException(status_code=422, detail="Requested outputs are not supported for this product collection")
    snapshot = search.search_area_snapshot
    aoi, area_status = _area_from_search(snapshot)
    geometry = shape(aoi)
    if geometry.is_empty or not geometry.is_valid:
        raise HTTPException(status_code=422, detail="Stored AOI snapshot is invalid")
    if _area_envelope_km2(geometry) > settings.aquasentinel_max_processing_area_km2:
        raise HTTPException(status_code=413, detail="Selected AOI exceeds the configured processing-area limit")
    _validate_product_intersection(session, product, aoi)
    canonical = json.dumps({"user": str(user.id), "product": str(product.id), "search": str(search.id), "outputs": sorted(payload.requested_outputs), "parameters": payload.parameters}, sort_keys=True, separators=(",", ":"))
    key = hashlib.sha256(canonical.encode()).hexdigest()
    existing = session.scalar(select(ProcessingJob).where(ProcessingJob.idempotency_key == key))
    if existing:
        return _job_out(existing)
    job = ProcessingJob(submitted_by_user_id=user.id, catalogue_product_id=product.id, catalogue_search_id=search.id, processing_type=processing_type, requested_outputs=payload.requested_outputs, parameters=payload.parameters, aoi_snapshot={"geometry": aoi, "source": search.search_area_source, "verification_status": area_status, "search_id": str(search.id)}, status="queued", current_stage="queued", idempotency_key=key, warnings=[], report={"scientific_scope": "surface observation/derived spectral context only", "aoi_source": search.search_area_source})
    session.add(job)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = session.scalar(select(ProcessingJob).where(ProcessingJob.idempotency_key == key))
        if existing is None:
            raise HTTPException(status_code=409, detail="Processing request could not be queued") from None
        return _job_out(existing)
    session.refresh(job)
    return _job_out(job)


@router.get("/api/v1/processing/jobs", response_model=list[ProcessingJobOut])
def list_jobs(session: SessionDep, user: ReaderDep, limit: int = Query(default=50, ge=1, le=200), offset: int = Query(default=0, ge=0, le=100_000)):
    user = _require_user(user)
    query = select(ProcessingJob).order_by(ProcessingJob.created_at.desc()).limit(limit).offset(offset)
    if user.role not in {"admin", "operator"}:
        query = query.where(ProcessingJob.submitted_by_user_id == user.id)
    return [_job_out(job) for job in session.scalars(query)]


@router.get("/api/v1/processing/jobs/{job_id}", response_model=ProcessingJobOut)
def get_job(job_id: UUID, session: SessionDep, user: ReaderDep):
    user = _require_user(user)
    job = session.get(ProcessingJob, job_id)
    if job is None or (user.role not in {"admin", "operator"} and job.submitted_by_user_id != user.id):
        raise HTTPException(status_code=404, detail="Processing job not found")
    return _job_out(job)


@router.post("/api/v1/processing/jobs/{job_id}/cancel", response_model=ProcessingJobOut)
def cancel_job(job_id: UUID, request: Request, session: SessionDep, user: SubmitterDep):
    require_csrf(request)
    user = _require_user(user)
    job = session.get(ProcessingJob, job_id)
    if job is None or (user.role != "admin" and job.submitted_by_user_id != user.id):
        raise HTTPException(status_code=404, detail="Processing job not found")
    if job.status in {"succeeded", "failed", "cancelled", "blocked_dependency"}:
        return _job_out(job)
    now = datetime.now(UTC)
    job.cancellation_requested_at = now
    if job.status == "queued":
        job.status = "cancelled"
        job.current_stage = "cancelled"
        job.completed_at = now
    session.commit()
    session.refresh(job)
    return _job_out(job)


@router.get("/api/v1/rasters", response_model=list[RasterAssetOut])
def list_rasters(session: SessionDep, user: ReaderDep, product_id: UUID | None = None, limit: int = Query(default=100, ge=1, le=500), offset: int = Query(default=0, ge=0, le=100_000)):
    _require_user(user)
    query = select(RasterAsset).where(RasterAsset.is_active.is_(True), RasterAsset.deleted_at.is_(None)).order_by(RasterAsset.created_at.desc()).limit(limit).offset(offset)
    if product_id:
        query = query.where(RasterAsset.source_catalogue_product_id == product_id)
    return [_raster_out(asset) for asset in session.scalars(query)]


def _asset_or_404(session, asset_id: UUID) -> RasterAsset:
    asset = session.scalar(select(RasterAsset).where(RasterAsset.id == asset_id, RasterAsset.is_active.is_(True), RasterAsset.deleted_at.is_(None)))
    if asset is None:
        raise HTTPException(status_code=404, detail="Raster asset not found")
    return asset


@router.get("/api/v1/rasters/{asset_id}", response_model=RasterAssetOut)
def get_raster(asset_id: UUID, session: SessionDep, user: ReaderDep):
    _require_user(user)
    return _raster_out(_asset_or_404(session, asset_id))


@router.get("/api/v1/rasters/{asset_id}/download")
def download_raster(asset_id: UUID, session: SessionDep, user: ReaderDep):
    _require_user(user)
    asset = _asset_or_404(session, asset_id)
    try:
        path = storage.path_for(asset.storage_key)
    except ValueError:
        raise HTTPException(status_code=404, detail="Raster asset is unavailable") from None
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Raster asset file is unavailable")
    return FileResponse(path, media_type="image/tiff; application=geotiff; profile=cloud-optimized", filename=f"aquasentinel-{asset.id}.tif")


@router.get("/api/v1/rasters/{asset_id}/tiles/{z}/{x}/{y}")
def raster_tile(asset_id: UUID, z: int, x: int, y: int, session: SessionDep, user: ReaderDep, band: int = Query(default=1, ge=1, le=16), minimum: float | None = None, maximum: float | None = None):
    _require_user(user)
    asset = _asset_or_404(session, asset_id)
    if not 0 <= z <= 22 or not 0 <= x < 2**z or not 0 <= y < 2**z:
        raise HTTPException(status_code=422, detail="Invalid XYZ tile coordinate")
    if minimum is not None and maximum is not None and minimum >= maximum:
        raise HTTPException(status_code=422, detail="Tile minimum must be less than maximum")
    try:
        path = storage.path_for(asset.storage_key)
    except ValueError:
        raise HTTPException(status_code=404, detail="Raster asset is unavailable") from None
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Raster asset file is unavailable")
    try:
        png = render_xyz_tile(path, z, x, y, band, minimum, maximum, asset.indicator_id)
    except ImportError:
        raise HTTPException(status_code=503, detail="Raster tile dependencies are not installed") from None
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})


def render_xyz_tile(path: Path, z: int, x: int, y: int, band: int, minimum: float | None, maximum: float | None, indicator_id: str) -> bytes:
    import numpy as np
    import rasterio
    from affine import Affine
    from rasterio.enums import Resampling
    from rasterio.vrt import WarpedVRT

    world = 20037508.342789244
    span = 2 * world / (2**z)
    west = -world + x * span
    north = world - y * span
    transform = Affine(span / 256, 0, west, 0, -span / 256, north)
    with rasterio.open(path) as source:
        if band > source.count:
            raise ValueError("Requested raster band is unavailable")
        with WarpedVRT(source, crs="EPSG:3857", transform=transform, width=256, height=256, resampling=Resampling.bilinear, nodata=source.nodata) as vrt:
            data = vrt.read(band, masked=True).astype(np.float32)
    values = data.filled(np.nan)
    valid = np.isfinite(values)
    if not valid.any():
        return _encode_png(np.zeros((256, 256, 4), dtype=np.uint8))
    low = minimum if minimum is not None else (float(np.nanmin(values)) if indicator_id not in {"ndwi", "mndwi", "ndvi"} else -1.0)
    high = maximum if maximum is not None else (float(np.nanmax(values)) if indicator_id not in {"ndwi", "mndwi", "ndvi"} else 1.0)
    if not math.isfinite(low) or not math.isfinite(high) or low >= high:
        raise ValueError("Raster has no renderable numeric range")
    normalized = np.clip((values - low) / (high - low), 0, 1)
    normalized = np.where(valid, normalized, 0.0)
    rgba = np.zeros((256, 256, 4), dtype=np.uint8)
    if indicator_id in {"ndwi", "mndwi", "ndvi"}:
        t = normalized
        rgba[..., 0] = np.where(t < 0.5, 24 + t * 2 * 190, 119 + (t - 0.5) * 2 * 126).clip(0, 255).astype(np.uint8)
        rgba[..., 1] = np.where(t < 0.5, 72 + t * 2 * 150, 147 - (t - 0.5) * 2 * 30).clip(0, 255).astype(np.uint8)
        rgba[..., 2] = np.where(t < 0.5, 106 + t * 2 * 129, 235 - (t - 0.5) * 2 * 190).clip(0, 255).astype(np.uint8)
    else:
        rgba[..., 0] = (20 + normalized * 32).astype(np.uint8)
        rgba[..., 1] = (75 + normalized * 120).astype(np.uint8)
        rgba[..., 2] = (145 + normalized * 90).astype(np.uint8)
    rgba[..., 3] = np.where(valid, 220, 0).astype(np.uint8)
    return _encode_png(rgba)


def _encode_png(rgba) -> bytes:
    import struct
    import zlib

    raw = b"".join(b"\x00" + row.tobytes() for row in rgba)

    def chunk(kind: bytes, data: bytes) -> bytes:
        payload = kind + data
        return struct.pack(">I", len(data)) + payload + struct.pack(">I", zlib.crc32(payload) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", 256, 256, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")


@router.get("/api/v1/environmental-datasets", response_model=list[EnvironmentalDatasetOut])
def list_environmental_datasets(session: SessionDep, user: ReaderDep, limit: int = Query(default=100, ge=1, le=500)):
    _require_user(user)
    rows = session.scalars(select(EnvironmentalDataset).where(EnvironmentalDataset.is_active.is_(True)).order_by(EnvironmentalDataset.created_at.desc()).limit(limit))
    response = []
    for row in rows:
        path = storage.path_for(row.storage_key)
        response.append(EnvironmentalDatasetOut(id=row.id, dataset_type=row.dataset_type, name=row.name, source_name=row.source_name, source_url=row.source_url, source_version=row.source_version, licence=row.licence, source_accessed_at=row.source_accessed_at, acquisition_period=row.acquisition_period, native_resolution=row.native_resolution, crs=row.crs, units=row.units, file_size_bytes=path.stat().st_size if path.is_file() else 0, checksum_sha256=row.checksum_sha256, metadata=row.dataset_metadata, created_at=row.created_at).model_dump(mode="json"))
    return response


@router.get("/api/v1/environmental-datasets/sources")
def environmental_sources(user: ReaderDep):
    _require_user(user)
    return [
        {"source_id": "copernicus-dem-glo-90", "name": "Copernicus DEM GLO-90", "dataset_type": "elevation_dsm", "source_url": "https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM", "native_resolution": "approximately 90 m", "units": "metres; source vertical reference must be retained", "access_method": "CDSE user download or provenance-validated GeoTIFF import", "credentials_required_for_automated_download": True, "source_adapter_available": False, "limitations": "Digital Surface Model; buildings and vegetation may contribute."},
        {"source_id": "chirps-v3", "name": "CHIRPS v3 monthly rainfall", "dataset_type": "precipitation_monthly", "source_url": "https://www.chc.ucsb.edu/data/chirps3", "native_resolution": "0.05 degree (~5 km; latitude-dependent ground distance)", "units": "mm/month", "access_method": "explicit queued request for a selected YYYY-MM product or provenance-validated GeoTIFF import", "credentials_required_for_automated_download": False, "source_adapter_available": True, "limitations": "Satellite/gauge estimate on a coarse grid, not a local IoT rain-gauge measurement."},
    ]


@router.post("/api/v1/environmental-datasets/chirps/monthly", response_model=ProcessingJobOut, status_code=202)
def queue_chirps_monthly(payload: ChirpsMonthlyImportIn, request: Request, session: SessionDep, user: SubmitterDep):
    require_csrf(request)
    user = _require_user(user)
    if payload.year > datetime.now(UTC).year:
        raise HTTPException(status_code=422, detail="CHIRPS period cannot be in the future")
    canonical = f"chirps-v3-monthly:{payload.year:04d}-{payload.month:02d}"
    key = hashlib.sha256(canonical.encode()).hexdigest()
    existing = session.scalar(select(ProcessingJob).where(ProcessingJob.idempotency_key == key))
    if existing:
        return _job_out(existing)
    job = ProcessingJob(
        submitted_by_user_id=user.id, catalogue_product_id=None, catalogue_search_id=None,
        environmental_source="chirps-v3-monthly", source_period=f"{payload.year:04d}-{payload.month:02d}",
        processing_type="chirps_monthly_ingest", requested_outputs=["precipitation"], parameters={},
        aoi_snapshot={"source": "provider_native_global_grid", "native_resolution": "0.05 degree"},
        status="queued", current_stage="queued", idempotency_key=key, warnings=[], report={"dataset_class": "satellite_gauge_precipitation_estimate"},
    )
    session.add(job)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        existing = session.scalar(select(ProcessingJob).where(ProcessingJob.idempotency_key == key))
        if existing is None:
            raise HTTPException(status_code=409, detail="CHIRPS ingestion could not be queued") from None
        return _job_out(existing)
    session.refresh(job)
    return _job_out(job)


@router.get("/api/v1/environmental-datasets/{dataset_id}/download")
def download_environmental_dataset(dataset_id: UUID, session: SessionDep, user: ReaderDep):
    _require_user(user)
    row = session.scalar(select(EnvironmentalDataset).where(EnvironmentalDataset.id == dataset_id, EnvironmentalDataset.is_active.is_(True)))
    if row is None:
        raise HTTPException(status_code=404, detail="Environmental dataset not found")
    path = storage.path_for(row.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Environmental dataset file is unavailable")
    return FileResponse(path, media_type="image/tiff; application=geotiff", filename=f"aquasentinel-environment-{row.id}.tif")


@router.post("/api/v1/environmental-datasets/import", response_model=EnvironmentalDatasetOut, status_code=201)
async def import_environmental_geotiff(
    request: Request,
    session: SessionDep,
    user: Annotated[User | None, Depends(require_roles("admin"))],
    dataset_type: str = Query(min_length=2, max_length=64),
    name: str = Query(min_length=2, max_length=240),
    source_name: str = Query(min_length=2, max_length=240),
    licence: str = Query(min_length=2, max_length=500),
    crs: str = Query(min_length=3, max_length=80),
    source_accessed_at: datetime = Query(),
    native_resolution: str | None = Query(default=None, max_length=80),
    units: str | None = Query(default=None, max_length=80),
    source_url: str | None = Query(default=None, max_length=2000),
    source_version: str | None = Query(default=None, max_length=120),
    acquisition_period: str | None = Query(default=None, max_length=120),
):
    if user is None:
        raise HTTPException(status_code=401, detail="Human administrator session required")
    require_csrf(request)
    if source_accessed_at.tzinfo is None:
        raise HTTPException(status_code=422, detail="Source access time must include a timezone")
    if source_url and not source_url.startswith("https://"):
        raise HTTPException(status_code=422, detail="Source URL must use HTTPS")
    if not crs.upper().startswith(("EPSG:", "URN:OGC:DEF:CRS:EPSG::")):
        raise HTTPException(status_code=422, detail="CRS must be explicit, for example EPSG:4326")
    content_type = request.headers.get("content-type", "").split(";", 1)[0].lower()
    if content_type not in {"image/tiff", "application/geotiff", "application/octet-stream"}:
        raise HTTPException(status_code=415, detail="Upload a GeoTIFF raster")
    temporary = storage.stage_path(".tif")
    size = 0
    signature = bytearray()
    digest = hashlib.sha256()
    stored = None
    try:
        with temporary.open("xb") as destination:
            async for chunk in request.stream():
                size += len(chunk)
                if size > settings.aquasentinel_max_upload_bytes:
                    raise HTTPException(status_code=413, detail="Environmental raster exceeds configured upload limit")
                if len(signature) < 4:
                    signature.extend(chunk[: 4 - len(signature)])
                digest.update(chunk)
                destination.write(chunk)
        if bytes(signature) not in {b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+"}:
            raise HTTPException(status_code=422, detail="Upload does not have a GeoTIFF header")
        try:
            import rasterio
        except ImportError:
            raise HTTPException(status_code=503, detail="Rasterio must be installed to validate raster uploads") from None
        try:
            with rasterio.open(temporary) as dataset:
                if not dataset.crs or not dataset.width or not dataset.height or dataset.count > 64:
                    raise HTTPException(status_code=422, detail="Raster has incomplete CRS/dimensions or too many bands")
                actual_crs = dataset.crs.to_string()
                if actual_crs.upper() != crs.upper():
                    raise HTTPException(status_code=422, detail=f"Submitted CRS does not match raster CRS ({actual_crs})")
                raster_metadata = {"width": dataset.width, "height": dataset.height, "band_count": dataset.count, "bounds": list(dataset.bounds), "transform": list(dataset.transform), "dtypes": list(dataset.dtypes), "nodata": list(dataset.nodatavals)}
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(status_code=422, detail="GeoTIFF could not be opened or validated") from None
        key = storage.new_key("environmental", ".tif")
        stored = storage.promote(temporary, key)
        row = EnvironmentalDataset(dataset_type=dataset_type, name=name, source_name=source_name, source_url=source_url, source_version=source_version, licence=licence, source_accessed_at=source_accessed_at.astimezone(UTC), acquisition_period=acquisition_period, native_resolution=native_resolution, crs=crs, units=units, storage_key=stored.storage_key, checksum_sha256=stored.sha256, dataset_metadata={"raster": raster_metadata, "uploaded_by": str(user.id), "upload_sha256": digest.hexdigest()})
        session.add(row)
        session.commit()
        session.refresh(row)
        return EnvironmentalDatasetOut(id=row.id, dataset_type=row.dataset_type, name=row.name, source_name=row.source_name, source_url=row.source_url, source_version=row.source_version, licence=row.licence, source_accessed_at=row.source_accessed_at, acquisition_period=row.acquisition_period, native_resolution=row.native_resolution, crs=row.crs, units=row.units, file_size_bytes=stored.size_bytes, checksum_sha256=row.checksum_sha256, metadata=row.dataset_metadata, created_at=row.created_at).model_dump(mode="json")
    except Exception:
        session.rollback()
        if stored:
            storage.path_for(stored.storage_key).unlink(missing_ok=True)
        raise
    finally:
        temporary.unlink(missing_ok=True)


@router.get("/api/v1/environmental-datasets/{dataset_id}/tiles/{z}/{x}/{y}")
def environmental_tile(dataset_id: UUID, z: int, x: int, y: int, session: SessionDep, user: ReaderDep, minimum: float | None = None, maximum: float | None = None):
    _require_user(user)
    if not 0 <= z <= 22 or not 0 <= x < 2**z or not 0 <= y < 2**z:
        raise HTTPException(status_code=422, detail="Invalid XYZ tile coordinate")
    row = session.scalar(select(EnvironmentalDataset).where(EnvironmentalDataset.id == dataset_id, EnvironmentalDataset.is_active.is_(True)))
    if row is None:
        raise HTTPException(status_code=404, detail="Environmental dataset not found")
    path = storage.path_for(row.storage_key)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Environmental dataset file is unavailable")
    try:
        png = render_xyz_tile(path, z, x, y, 1, minimum, maximum, row.dataset_type)
    except ImportError:
        raise HTTPException(status_code=503, detail="Raster tile dependencies are not installed") from None
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return Response(content=png, media_type="image/png", headers={"Cache-Control": "private, max-age=300"})
