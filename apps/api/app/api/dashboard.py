from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select

from app.api.dependencies import SessionDep, require_roles
from app.models import (
    AssessmentRun,
    EnvironmentalDataset,
    FieldSample,
    GroundwaterLevel,
    IoTDevice,
    ProcessingJob,
    RasterAsset,
    SamplingCandidate,
    SamplingPlan,
    SamplingSite,
    SatelliteCatalogItem,
    SensorReading,
    StudyArea,
    User,
)
from app.services.device_health import calculate_device_health

router = APIRouter(prefix="/api/v1/dashboard", tags=["dashboard"])
ReaderDep = Annotated[User | None, Depends(require_roles("admin", "operator", "viewer"))]


@router.get("/summary")
def dashboard_summary(
    session: SessionDep,
    _: ReaderDep,
    period_hours: Annotated[int, Query(ge=1, le=720)] = 24,
) -> dict:
    now = datetime.now(UTC)
    period_start = now - timedelta(hours=period_hours)
    devices = session.scalars(
        select(IoTDevice)
        .where(IoTDevice.deleted_at.is_(None))
        .order_by(IoTDevice.external_device_id)
    ).all()

    latest_by_device = (
        select(
            SensorReading.device_id.label("device_id"),
            SensorReading.id.label("reading_id"),
            func.row_number()
            .over(partition_by=SensorReading.device_id, order_by=SensorReading.received_at.desc())
            .label("rank"),
        )
        .subquery()
    )
    latest_ids = dict(
        session.execute(
            select(latest_by_device.c.device_id, latest_by_device.c.reading_id).where(
                latest_by_device.c.rank == 1
            )
        ).all()
    )
    latest_readings = {
        reading.id: reading
        for reading in session.scalars(
            select(SensorReading).where(SensorReading.id.in_(list(latest_ids.values())))
        ).all()
    } if latest_ids else {}

    device_rows: list[dict] = []
    counts = {
        "registered": len(devices),
        "online": 0,
        "stale": 0,
        "offline": 0,
        "never_connected": 0,
        "disabled": 0,
    }
    for device in devices:
        latest = latest_readings.get(latest_ids.get(device.id))
        health = calculate_device_health(device, latest, now=now)
        state = str(health["status"])
        count_key = "disabled" if state in {"disabled", "inactive"} else state
        counts[count_key] += 1
        device_rows.append(
            {
                "id": str(device.id),
                "device_id": device.external_device_id,
                "device_name": device.device_name,
                "status": state,
                "sample_source": device.sample_source,
                "station_id": device.station_id,
                "firmware_version": device.firmware_version,
                "hardware_model": device.hardware_model,
                "last_seen_at": health["last_seen_at"],
                "first_seen_at": device.first_seen_at,
                "last_ip": device.last_ip,
                "seconds_since_contact": health["seconds_since_contact"],
                "wifi_rssi_dbm": health["wifi_rssi_dbm"],
                "latest_received_at": health["latest_received_at"],
                "latest_temperature_c": (
                    float(latest.water_temp_c) if latest and latest.temperature_valid and latest.water_temp_c is not None else None
                ),
                "latest_probe_voltage_mv": float(latest.tds_probe_voltage_mv) if latest else None,
            }
        )

    reading_count = session.scalar(
        select(func.count()).select_from(SensorReading).where(SensorReading.received_at >= period_start)
    ) or 0
    latest_reading_at = session.scalar(select(func.max(SensorReading.received_at)))
    recent_rows = session.execute(
        select(SensorReading, IoTDevice.external_device_id)
        .join(IoTDevice, IoTDevice.id == SensorReading.device_id)
        .order_by(SensorReading.received_at.desc())
        .limit(10)
    ).all()
    recent = [
        {
            "id": str(reading.id),
            "device_id": external_id,
            "station_id": reading.station_id,
            "boot_id": reading.boot_id,
            "sequence": reading.sequence,
            "received_at_utc": reading.received_at,
            "sampled_at_utc": reading.sampled_at,
            "tds_probe_voltage_mv": float(reading.tds_probe_voltage_mv),
            "water_temp_c": (
                float(reading.water_temp_c)
                if reading.temperature_valid and reading.water_temp_c is not None
                else None
            ),
            "temperature_valid": reading.temperature_valid,
            "source": reading.sample_source,
            "wifi_rssi_dbm": reading.wifi_rssi_dbm,
        }
        for reading, external_id in recent_rows
    ]
    def table_count(model, *conditions) -> int:
        return int(session.scalar(select(func.count()).select_from(model).where(*conditions)) or 0)

    active_job_statuses = ("downloading", "validating", "preprocessing", "calculating", "publishing")
    platform_counts = {
        "satellite_products": table_count(SatelliteCatalogItem),
        "active_processing_jobs": table_count(ProcessingJob, ProcessingJob.status.in_(active_job_statuses)),
        "completed_processing_jobs": table_count(ProcessingJob, ProcessingJob.status == "succeeded"),
        "failed_processing_jobs": table_count(ProcessingJob, ProcessingJob.status == "failed"),
        "raster_assets": table_count(RasterAsset, RasterAsset.is_active.is_(True), RasterAsset.deleted_at.is_(None)),
        "environmental_datasets": table_count(EnvironmentalDataset, EnvironmentalDataset.is_active.is_(True)),
        "verified_sampling_sites": table_count(SamplingSite, SamplingSite.is_active.is_(True), SamplingSite.coordinate_status == "verified"),
        "field_samples": table_count(FieldSample, FieldSample.is_active.is_(True)),
        "groundwater_levels": table_count(GroundwaterLevel),
        "assessment_runs": table_count(AssessmentRun),
        "sampling_candidates": table_count(SamplingCandidate),
        "configured_study_areas": table_count(StudyArea, StudyArea.is_active.is_(True)),
        "verified_study_areas": table_count(StudyArea, StudyArea.is_active.is_(True), StudyArea.verification_status == "verified"),
    }

    activity: list[dict] = []
    activity_specs = (
        (ProcessingJob, "processing_job", lambda row: f"Processing job · {row.processing_type}", "status", "created_at", "/app/analysis"),
        (SatelliteCatalogItem, "satellite_product", lambda row: f"Catalogue product · {row.collection_id}", None, "created_at", "/app/satellite-data"),
        (FieldSample, "field_sample", lambda row: f"Field sample · {row.sample_code}", "quality_status", "created_at", "/app/field-data"),
        (AssessmentRun, "assessment", lambda row: "Environmental assessment run", "status", "created_at", "/app/assessments"),
        (SamplingPlan, "sampling_plan", lambda row: f"Sampling plan · version {row.version}", "status", "created_at", "/app/sampling-plan"),
    )
    for model, kind, title_fn, status_field, time_field, route in activity_specs:
        column = getattr(model, time_field)
        for row in session.scalars(select(model).order_by(column.desc()).limit(3)):
            timestamp = getattr(row, time_field)
            if timestamp and timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=UTC)
            activity.append({"kind": kind, "title": title_fn(row), "status": getattr(row, status_field) if status_field else None, "created_at_utc": timestamp, "id": str(row.id), "href": route})
    activity.sort(key=lambda item: item["created_at_utc"].timestamp() if item["created_at_utc"] else 0, reverse=True)
    return {
        "generated_at_utc": now,
        "period_start_utc": period_start,
        "period_hours": period_hours,
        "reading_count": reading_count,
        "latest_reading_at_utc": latest_reading_at,
        "device_counts": counts,
        "devices": device_rows,
        "recent_readings": recent,
        "platform_counts": platform_counts,
        "recent_activity": activity[:10],
    }
