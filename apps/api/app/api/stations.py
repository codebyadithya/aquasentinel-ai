from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from geoalchemy2.elements import WKTElement
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import SessionDep, require_admin, require_roles
from app.models import IoTDevice, MonitoringStation, User
from app.schemas.iot import StationCreateIn, StationOut, StationUpdateIn

router = APIRouter(prefix="/api/v1/stations", tags=["stations"])
AdminDep = Annotated[None, Depends(require_admin)]
ReaderDep = Annotated[User | None, Depends(require_roles("admin", "operator", "viewer"))]


def _station_query():
    return select(
        MonitoringStation,
        func.ST_X(MonitoringStation.location).label("longitude"),
        func.ST_Y(MonitoringStation.location).label("latitude"),
    )


def _output(row, session) -> dict:
    station, longitude, latitude = row
    values = StationOut.model_validate(station).model_dump()
    values["longitude"] = longitude
    values["latitude"] = latitude
    values["device_ids"] = list(
        session.scalars(
            select(IoTDevice.external_device_id)
            .where(IoTDevice.station_id == station.id)
            .order_by(IoTDevice.external_device_id)
        ).all()
    )
    return values


@router.post("", response_model=StationOut, status_code=201)
def create_station(payload: StationCreateIn, session: SessionDep, _: AdminDep):
    station = MonitoringStation(
        station_code=payload.station_code,
        name=payload.name,
        description=payload.description,
        classification=payload.station_type,
        operational_status=payload.status,
        coordinate_verification_status=payload.coordinate_verification_status,
        location=(WKTElement(f"POINT({payload.longitude} {payload.latitude})", srid=4326)
                  if payload.longitude is not None else None),
    )
    session.add(station)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status_code=409, detail="Station code is already registered") from exc
    row = session.execute(_station_query().where(MonitoringStation.id == station.id)).one()
    return _output(row, session)


@router.get("", response_model=list[StationOut])
def list_stations(session: SessionDep, _: ReaderDep):
    rows = session.execute(
        _station_query()
        .where(MonitoringStation.deleted_at.is_(None))
        .order_by(MonitoringStation.station_code)
    ).all()
    return [_output(row, session) for row in rows]


@router.get("/{station_id}", response_model=StationOut)
def get_station(station_id: UUID, session: SessionDep, _: ReaderDep):
    row = session.execute(
        _station_query().where(
            MonitoringStation.id == station_id,
            MonitoringStation.deleted_at.is_(None),
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Station not found")
    return _output(row, session)


@router.patch("/{station_id}", response_model=StationOut)
def update_station(station_id: UUID, payload: StationUpdateIn, session: SessionDep, _: AdminDep):
    station = session.scalar(
        select(MonitoringStation).where(
            MonitoringStation.id == station_id,
            MonitoringStation.deleted_at.is_(None),
        )
    )
    if station is None:
        raise HTTPException(status_code=404, detail="Station not found")
    values = payload.model_dump(exclude_unset=True)
    if "station_type" in values:
        station.classification = values.pop("station_type")
    if "status" in values:
        station.operational_status = values.pop("status")
    if "longitude" in values:
        longitude = values.pop("longitude")
        latitude = values.pop("latitude")
        station.location = (
            WKTElement(f"POINT({longitude} {latitude})", srid=4326)
            if longitude is not None
            else None
        )
        station.coordinate_verification_status = "unverified"
        station.coordinate_verified_at = None
        station.coordinate_verified_by = None
    if any(
        field in values
        for field in (
            "coordinate_source",
            "coordinate_source_url",
            "coordinate_verification_notes",
        )
    ):
        station.coordinate_verification_status = "unverified"
        station.coordinate_verified_at = None
        station.coordinate_verified_by = None
    for key, value in values.items():
        setattr(station, key, value)
    if station.location is None:
        station.coordinate_verification_status = "unverified"
        station.coordinate_verified_at = None
        station.coordinate_verified_by = None
    session.commit()
    row = session.execute(_station_query().where(MonitoringStation.id == station_id)).one()
    return _output(row, session)


@router.delete("/{station_id}", status_code=204)
def deactivate_station(station_id: UUID, session: SessionDep, _: AdminDep):
    station = session.scalar(
        select(MonitoringStation).where(
            MonitoringStation.id == station_id,
            MonitoringStation.deleted_at.is_(None),
        )
    )
    if station is None:
        raise HTTPException(status_code=404, detail="Station not found")
    from datetime import UTC, datetime

    station.operational_status = "decommissioned"
    station.deleted_at = datetime.now(UTC)
    session.commit()
    return None
