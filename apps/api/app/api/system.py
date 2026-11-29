from __future__ import annotations

import importlib.util
import os
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text

from app.api.dependencies import SessionDep, require_roles
from app.core.config import settings
from app.models import (
    AssessmentRun,
    EnvironmentalDataset,
    FieldSample,
    GroundwaterLevel,
    ProcessingJob,
    RasterAsset,
    SamplingSite,
    StudyArea,
    User,
)

router = APIRouter(prefix="/api/v1/system", tags=["system"])
AdminDep = Annotated[User | None, Depends(require_roles("admin"))]


def _count(session, model, *conditions) -> int:
    return int(session.scalar(select(func.count()).select_from(model).where(*conditions)) or 0)


@router.get("/status")
def system_status(session: SessionDep, _: AdminDep) -> dict:
    """Bounded local checks only; external catalogue access is never polled here."""
    try:
        postgis = session.execute(text("SELECT PostGIS_Full_Version()")).scalar_one_or_none()
    except Exception:
        postgis = None
        session.rollback()
    now = datetime.now(UTC)
    since = now - timedelta(seconds=max(30, settings.processing_worker_lease_seconds * 2))
    worker_heartbeat = session.scalar(
        select(func.max(ProcessingJob.last_heartbeat_at)).where(
            ProcessingJob.status.in_(["downloading", "validating", "preprocessing", "calculating", "publishing"])
        )
    )
    if worker_heartbeat and worker_heartbeat.tzinfo is None:
        worker_heartbeat = worker_heartbeat.replace(tzinfo=UTC)
    active_jobs = _count(
        session,
        ProcessingJob,
        ProcessingJob.status.in_(["downloading", "validating", "preprocessing", "calculating", "publishing"]),
    )
    storage = Path(settings.aquasentinel_storage_root).expanduser()
    storage_ok = storage.is_dir() and os.access(storage, os.W_OK)
    try:
        importlib.util.find_spec("rasterio")
        rasterio_available = importlib.util.find_spec("rasterio") is not None
    except (ImportError, ValueError):
        rasterio_available = False
    snap = settings.snap_gpt_path
    snap_available = bool(
        snap
        and (Path(snap).is_file() if os.path.sep in snap or "/" in snap else shutil.which(snap))
    )
    counts = {
        "study_areas": _count(session, StudyArea),
        "sampling_sites": _count(session, SamplingSite),
        "field_samples": _count(session, FieldSample),
        "groundwater_levels": _count(session, GroundwaterLevel),
        "environmental_datasets": _count(session, EnvironmentalDataset),
        "raster_assets": _count(session, RasterAsset, RasterAsset.is_active.is_(True)),
        "assessment_runs": _count(session, AssessmentRun),
    }
    return {
        "checked_at_utc": now.isoformat(),
        "api": {"status": "healthy"},
        "database": {"status": "connected", "engine": "postgresql+psycopg"},
        "postgis": {"status": "available" if postgis else "unavailable", "version": postgis},
        "worker": {
            "status": "active_job_heartbeat_recent"
            if worker_heartbeat and worker_heartbeat >= since
            else "idle_or_unverified",
            "active_jobs": active_jobs,
            "last_job_heartbeat_utc": worker_heartbeat.isoformat() if worker_heartbeat else None,
            "note": "No separate idle worker heartbeat is implemented; an idle worker cannot be confirmed by this signal.",
        },
        "storage": {"status": "available_and_writable" if storage_ok else "missing_or_not_writable"},
        "optional_integrations": {
            "copernicus_catalogue": "not_checked_by_status_endpoint",
            "cdse_product_download": "configured"
            if settings.cdse_username
            and settings.cdse_username.get_secret_value()
            and settings.cdse_password
            and settings.cdse_password.get_secret_value()
            else "configuration_required",
            "rasterio": "available" if rasterio_available else "dependency_blocked",
            "snap_gpt": "available" if snap_available else "dependency_blocked",
            "ai": "configured"
            if settings.ai_provider == "openai"
            and settings.openai_api_key
            and settings.openai_api_key.get_secret_value()
            else "disabled_or_unconfigured",
        },
        "scientific_data_counts": counts,
    }
