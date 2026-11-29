from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.api.dependencies import SessionDep, authenticated_device, require_roles
from app.models import IoTDevice, MonitoringStation, SensorReading, User
from app.schemas.iot import IngestResult, ReadingIn, ReadingOut, SampleSource
from app.services.telemetry import telemetry_hub

router = APIRouter(prefix="/api/v1/readings", tags=["readings"])
ReaderDep = Annotated[User | None, Depends(require_roles("admin", "operator", "viewer"))]
DeviceDep = Annotated[IoTDevice, Depends(authenticated_device)]


@router.post("", response_model=IngestResult, status_code=status.HTTP_201_CREATED)
def ingest_reading(
    payload: ReadingIn,
    request: Request,
    response: Response,
    session: SessionDep,
    device: DeviceDep,
) -> IngestResult:
    if payload.device_id != device.external_device_id:
        raise HTTPException(status_code=403, detail="Authenticated device does not match payload device_id")
    if payload.source != device.sample_source:
        raise HTTPException(status_code=422, detail="Sample source does not match device classification")
    if payload.station_id is not None and payload.station_id != device.station_id:
        raise HTTPException(status_code=422, detail="station_id must match the device's assigned station")

    station_id = device.station_id
    if station_id is not None:
        station = session.scalar(select(MonitoringStation).where(MonitoringStation.id == station_id))
        if station is None or station.deleted_at is not None or station.operational_status in {
            "inactive", "decommissioned"
        }:
            raise HTTPException(status_code=409, detail="Assigned monitoring station is unavailable")

    received_at = datetime.now(UTC)
    source_ip = request.client.host if request.client else None
    if device.first_seen_at is None:
        device.first_seen_at = received_at
    device.last_seen_at = received_at
    device.last_ip = source_ip
    if payload.firmware_version:
        device.firmware_version = payload.firmware_version
    if payload.hardware_model:
        device.hardware_model = payload.hardware_model

    sampled_at = payload.sampled_at_utc.astimezone(UTC) if payload.sampled_at_utc else None
    values = {
        "device_id": device.id,
        "station_id": station_id,
        "boot_id": payload.boot_id,
        "sequence": payload.sequence,
        "sampled_at": sampled_at,
        "received_at": received_at,
        "tds_adc_raw": payload.tds_adc_raw,
        "tds_probe_voltage_mv": payload.tds_probe_voltage_mv,
        "water_temp_c": payload.water_temp_c,
        "temperature_valid": payload.temperature_valid,
        "calibration_status": payload.calibration_status,
        "sample_source": payload.source,
        "quality_flags": [] if payload.temperature_valid else ["temperature_invalid"],
        "wifi_rssi_dbm": payload.wifi_rssi_dbm,
    }
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        statement = pg_insert(SensorReading).values(**values)
        statement = statement.on_conflict_do_nothing(
            constraint="uq_sensor_readings_device_boot_sequence"
        )
    elif dialect == "sqlite":
        statement = sqlite_insert(SensorReading).values(**values)
        statement = statement.on_conflict_do_nothing(
            index_elements=[SensorReading.device_id, SensorReading.boot_id, SensorReading.sequence]
        )
    else:
        raise HTTPException(status_code=503, detail="Configured database does not support idempotent telemetry writes")
    inserted = session.execute(
        statement.returning(SensorReading.id, SensorReading.received_at)
    ).one_or_none()
    session.commit()

    if inserted is None:
        response.status_code = status.HTTP_200_OK
        existing = session.scalar(
            select(SensorReading).where(
                SensorReading.device_id == device.id,
                SensorReading.boot_id == payload.boot_id,
                SensorReading.sequence == payload.sequence,
            )
        )
        existing_received_at = existing.received_at if existing else None
        if existing_received_at is not None and existing_received_at.tzinfo is None:
            existing_received_at = existing_received_at.replace(tzinfo=UTC)
        return IngestResult(
            accepted=True,
            duplicate=True,
            device_id=device.external_device_id,
            sequence=payload.sequence,
            received_at_utc=existing_received_at,
        )

    event = {
        "type": "sensor.reading.accepted",
        "reading_id": str(inserted.id),
        "device_id": device.external_device_id,
        "station_id": str(station_id) if station_id else None,
        "boot_id": payload.boot_id,
        "sequence": payload.sequence,
        "sampled_at_utc": sampled_at.isoformat() if sampled_at else None,
        "received_at_utc": received_at.isoformat(),
        "tds_adc_raw": payload.tds_adc_raw,
        "tds_probe_voltage_mv": float(payload.tds_probe_voltage_mv),
        "water_temp_c": float(payload.water_temp_c) if payload.water_temp_c is not None else None,
        "temperature_valid": payload.temperature_valid,
        "quality_flags": [] if payload.temperature_valid else ["temperature_invalid"],
        "calibration_status": payload.calibration_status,
        "source": payload.source,
        "wifi_rssi_dbm": payload.wifi_rssi_dbm,
    }
    telemetry_hub.publish(event)
    return IngestResult(
        accepted=True,
        duplicate=False,
        device_id=device.external_device_id,
        sequence=payload.sequence,
        received_at_utc=received_at,
    )


@router.get("", response_model=list[ReadingOut])
def list_readings(
    session: SessionDep,
    _: ReaderDep,
    device_id: str | None = None,
    station_id: UUID | None = None,
    source: SampleSource | None = None,
    received_from: datetime | None = None,
    received_to: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
):
    if received_from and (received_from.tzinfo is None or received_from.utcoffset() is None):
        raise HTTPException(status_code=422, detail="received_from must include a timezone")
    if received_to and (received_to.tzinfo is None or received_to.utcoffset() is None):
        raise HTTPException(status_code=422, detail="received_to must include a timezone")
    if received_from and received_to and received_from > received_to:
        raise HTTPException(status_code=422, detail="received_from must not be after received_to")
    if received_from:
        received_from = received_from.astimezone(UTC)
    if received_to:
        received_to = received_to.astimezone(UTC)
    query = select(SensorReading, IoTDevice.external_device_id).join(
        IoTDevice, SensorReading.device_id == IoTDevice.id
    )
    if device_id:
        query = query.where(IoTDevice.external_device_id == device_id)
    if station_id:
        query = query.where(SensorReading.station_id == station_id)
    if source:
        query = query.where(SensorReading.sample_source == source)
    if received_from:
        query = query.where(SensorReading.received_at >= received_from)
    if received_to:
        query = query.where(SensorReading.received_at <= received_to)
    rows = session.execute(query.order_by(SensorReading.received_at.desc()).limit(limit)).all()
    return [
        ReadingOut(
            id=reading.id,
            device_id=external_id,
            station_id=reading.station_id,
            boot_id=reading.boot_id,
            sequence=reading.sequence,
            sampled_at_utc=reading.sampled_at,
            received_at_utc=reading.received_at,
            tds_adc_raw=reading.tds_adc_raw,
            tds_probe_voltage_mv=reading.tds_probe_voltage_mv,
            water_temp_c=reading.water_temp_c,
            temperature_valid=reading.temperature_valid,
            calibration_status=reading.calibration_status,
            source=reading.sample_source,
            wifi_rssi_dbm=reading.wifi_rssi_dbm,
        )
        for reading, external_id in rows
    ]
