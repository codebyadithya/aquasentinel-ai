from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import SessionDep, require_admin, require_roles
from app.models import IoTDevice, MonitoringStation, SensorReading, User
from app.schemas.iot import DeviceOut, DeviceProvisionIn, DeviceUpdateIn, DeviceHealthOut, ProvisionedDeviceOut
from app.security.tokens import generate_device_token, token_digest
from app.services.device_health import calculate_device_health

router = APIRouter(prefix="/api/v1", tags=["devices"])
AdminDep = Annotated[None, Depends(require_admin)]
ReaderDep = Annotated[User | None, Depends(require_roles("admin", "operator", "viewer"))]


def _device_or_404(session: Session, external_id: str) -> IoTDevice:
    device = session.scalar(
        select(IoTDevice).where(
            IoTDevice.external_device_id == external_id,
            IoTDevice.deleted_at.is_(None),
        )
    )
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    return device


def _validate_station(session: Session, station_id: UUID | None) -> None:
    if station_id is None:
        return
    station = session.scalar(
        select(MonitoringStation).where(
            MonitoringStation.id == station_id,
            MonitoringStation.deleted_at.is_(None),
        )
    )
    if station is None or station.operational_status in {"inactive", "decommissioned"}:
        raise HTTPException(status_code=422, detail="Station is unavailable for device assignment")


@router.post("/admin/devices", response_model=ProvisionedDeviceOut, status_code=201)
def provision_device(payload: DeviceProvisionIn, session: SessionDep, _: AdminDep):
    _validate_station(session, payload.station_id)
    token = generate_device_token()
    now = datetime.now(UTC)
    device = IoTDevice(
        external_device_id=payload.device_id,
        device_name=payload.device_name,
        hardware_model=payload.hardware_model,
        firmware_version=payload.firmware_version,
        sample_source=payload.sample_source,
        station_id=payload.station_id,
        status="active",
        auth_token_hash=token_digest(token),
        token_issued_at=now,
    )
    session.add(device)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status_code=409, detail="Device ID is already registered") from exc
    session.refresh(device)
    values = DeviceOut.model_validate(device).model_dump()
    values["device_token"] = token
    return values


@router.get("/devices", response_model=list[DeviceOut])
def list_devices(session: SessionDep, _: ReaderDep):
    devices = session.scalars(
        select(IoTDevice)
        .where(IoTDevice.deleted_at.is_(None))
        .order_by(IoTDevice.external_device_id)
    ).all()
    return devices


@router.get("/devices/{device_id}", response_model=DeviceOut)
def get_device(device_id: str, session: SessionDep, _: ReaderDep):
    return _device_or_404(session, device_id)


@router.patch("/admin/devices/{device_id}", response_model=DeviceOut)
def update_device(device_id: str, payload: DeviceUpdateIn, session: SessionDep, _: AdminDep):
    device = _device_or_404(session, device_id)
    values = payload.model_dump(exclude_unset=True)
    if "station_id" in values:
        _validate_station(session, values["station_id"])
    if values.get("status") == "disabled":
        device.deactivated_at = datetime.now(UTC)
    elif values.get("status") == "active":
        device.deactivated_at = None
    for key, value in values.items():
        setattr(device, key, value)
    session.commit()
    session.refresh(device)
    return device


@router.post("/admin/devices/{device_id}/token/rotate", response_model=ProvisionedDeviceOut)
def rotate_device_token(device_id: str, session: SessionDep, _: AdminDep):
    device = _device_or_404(session, device_id)
    token = generate_device_token()
    device.auth_token_hash = token_digest(token)
    device.token_issued_at = datetime.now(UTC)
    device.token_revoked_at = None
    session.commit()
    session.refresh(device)
    values = DeviceOut.model_validate(device).model_dump()
    values["device_token"] = token
    return values


@router.post("/admin/devices/{device_id}/token/revoke", status_code=204)
def revoke_device_token(device_id: str, session: SessionDep, _: AdminDep):
    device = _device_or_404(session, device_id)
    device.auth_token_hash = None
    device.token_revoked_at = datetime.now(UTC)
    session.commit()
    return None


@router.get("/devices/{device_id}/health", response_model=DeviceHealthOut)
def device_health(device_id: str, session: SessionDep, _: ReaderDep):
    device = _device_or_404(session, device_id)
    latest = session.scalar(
        select(SensorReading)
        .where(SensorReading.device_id == device.id)
        .order_by(SensorReading.received_at.desc())
        .limit(1)
    )
    return calculate_device_health(device, latest)
