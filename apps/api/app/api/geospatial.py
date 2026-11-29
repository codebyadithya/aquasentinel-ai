from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from geoalchemy2.elements import WKTElement
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import SessionDep, require_admin, require_roles
from app.models import IoTDevice, MonitoringStation, SensorReading, StudyArea, User
from app.schemas.geospatial import (
    StudyAreaImportIn,
    StudyAreaOut,
    StudyAreaVerificationIn,
)
from app.schemas.iot import CoordinateVerificationIn
from app.services.device_health import calculate_device_health
from app.services.geojson_validation import validate_study_area_geojson

router = APIRouter(prefix="/api/v1", tags=["geospatial"])
AdminDep = Annotated[User | None, Depends(require_admin)]
ReaderDep = Annotated[User | None, Depends(require_roles("admin", "operator", "viewer"))]


def _study_area_select():
    return select(StudyArea, func.ST_AsGeoJSON(StudyArea.geometry).label("geometry_json"))


def _study_area_output(row) -> dict:
    area, geometry_json = row
    values = {field: getattr(area, field) for field in StudyAreaOut.model_fields if field != "geometry"}
    values["geometry"] = json.loads(geometry_json)
    return StudyAreaOut.model_validate(values).model_dump()


@router.get("/study-areas", response_model=list[StudyAreaOut])
def list_study_areas(session: SessionDep, _: ReaderDep, active_only: bool = False):
    query = _study_area_select().order_by(StudyArea.name).limit(100)
    if active_only:
        query = query.where(StudyArea.is_active.is_(True))
    return [_study_area_output(row) for row in session.execute(query).all()]


@router.get("/study-areas/{study_area_id}", response_model=StudyAreaOut)
def get_study_area(study_area_id: UUID, session: SessionDep, _: ReaderDep):
    row = session.execute(_study_area_select().where(StudyArea.id == study_area_id)).one_or_none()
    if row is None:
        raise HTTPException(status_code=404, detail="Study area not found")
    return _study_area_output(row)


@router.post("/study-areas/import", response_model=StudyAreaOut, status_code=201)
def import_study_area(payload: StudyAreaImportIn, session: SessionDep, _: AdminDep):
    geometry = validate_study_area_geojson(payload.geojson)
    area = StudyArea(
        name=payload.name,
        slug=payload.slug,
        description=payload.description,
        geometry=WKTElement(geometry.wkt, srid=4326),
        source_name=payload.source_name,
        source_publisher=payload.source_publisher,
        source_url=str(payload.source_url) if payload.source_url else None,
        source_accessed_at=payload.source_accessed_at,
        licence=payload.licence,
        processing_method=payload.processing_method,
        verification_status=payload.verification_status,
        is_active=False,
    )
    session.add(area)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status_code=409, detail="Study-area slug is already registered") from exc
    row = session.execute(_study_area_select().where(StudyArea.id == area.id)).one()
    return _study_area_output(row)


@router.post("/study-areas/{study_area_id}/verify", response_model=StudyAreaOut)
def verify_study_area(
    study_area_id: UUID,
    payload: StudyAreaVerificationIn,
    session: SessionDep,
    admin: AdminDep,
):
    area = session.get(StudyArea, study_area_id)
    if area is None:
        raise HTTPException(status_code=404, detail="Study area not found")
    if admin is None:
        raise HTTPException(status_code=403, detail="A signed-in administrator is required to record verification")
    area.verification_status = "verified"
    area.verification_method = payload.verification_method
    area.verification_notes = payload.notes
    area.verified_by = admin.id
    area.verified_at = datetime.now(UTC)
    session.commit()
    return _study_area_output(session.execute(_study_area_select().where(StudyArea.id == area.id)).one())


@router.patch("/study-areas/{study_area_id}/active", response_model=StudyAreaOut)
def set_study_area_active(
    study_area_id: UUID,
    active: bool,
    session: SessionDep,
    _: AdminDep,
):
    area = session.get(StudyArea, study_area_id)
    if area is None:
        raise HTTPException(status_code=404, detail="Study area not found")
    if active and area.verification_status == "draft":
        raise HTTPException(status_code=409, detail="A draft boundary cannot be activated")
    if active:
        session.query(StudyArea).filter(StudyArea.is_active.is_(True)).update(
            {StudyArea.is_active: False}, synchronize_session=False
        )
        session.flush()
    area.is_active = active
    session.commit()
    return _study_area_output(session.execute(_study_area_select().where(StudyArea.id == area.id)).one())


@router.post("/stations/{station_id}/verify-coordinates")
def verify_station_coordinates(
    station_id: UUID,
    payload: CoordinateVerificationIn,
    session: SessionDep,
    admin: AdminDep,
):
    station = session.get(MonitoringStation, station_id)
    if station is None or station.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Monitoring station not found")
    if station.location is None:
        raise HTTPException(status_code=409, detail="A location must be assigned before verification")
    if admin is None:
        raise HTTPException(status_code=403, detail="A signed-in administrator is required to record verification")
    station.coordinate_source = payload.source
    station.coordinate_source_url = payload.source_url
    station.coordinate_verification_notes = "\n".join(
        value for value in (payload.method, payload.notes) if value
    )
    station.coordinate_verification_status = "verified"
    station.coordinate_verified_by = admin.id
    station.coordinate_verified_at = datetime.now(UTC)
    session.commit()
    return {"station_id": str(station.id), "coordinate_verification_status": "verified"}


@router.get("/geospatial/stations")
def stations_geojson(
    session: SessionDep,
    user: ReaderDep,
    west: float | None = Query(default=None, ge=-180, le=180),
    south: float | None = Query(default=None, ge=-90, le=90),
    east: float | None = Query(default=None, ge=-180, le=180),
    north: float | None = Query(default=None, ge=-90, le=90),
    include_unverified: bool = False,
    include_inactive: bool = False,
    limit: int = Query(default=500, ge=1, le=1000),
    offset: int = Query(default=0, ge=0, le=100_000),
):
    bbox_values = (west, south, east, north)
    if any(value is not None for value in bbox_values):
        if any(value is None for value in bbox_values) or west >= east or south >= north:
            raise HTTPException(status_code=422, detail="Provide a valid west,south,east,north bounding box")
    if include_unverified and (user is None or user.role != "admin"):
        raise HTTPException(status_code=403, detail="Only administrators may include unverified locations")

    query = select(
        MonitoringStation.id,
        MonitoringStation.station_code,
        MonitoringStation.name,
        MonitoringStation.coordinate_verification_status,
        MonitoringStation.coordinate_source,
        func.ST_AsGeoJSON(MonitoringStation.location).label("geometry_json"),
    ).where(MonitoringStation.location.is_not(None), MonitoringStation.deleted_at.is_(None))
    if not include_inactive:
        query = query.where(MonitoringStation.operational_status.in_(["planned", "active"]))
    if not include_unverified:
        query = query.where(MonitoringStation.coordinate_verification_status == "verified")
    else:
        query = query.where(
            MonitoringStation.coordinate_verification_status.in_(["verified", "unverified"])
        )
    if west is not None:
        envelope = func.ST_MakeEnvelope(west, south, east, north, 4326)
        query = query.where(func.ST_Intersects(MonitoringStation.location, envelope))
    rows = session.execute(query.order_by(MonitoringStation.station_code).offset(offset).limit(limit)).all()
    station_ids = [row.id for row in rows]
    if not station_ids:
        return {"type": "FeatureCollection", "features": [], "limit": limit, "offset": offset}

    device_rows = session.scalars(
        select(IoTDevice).where(IoTDevice.station_id.in_(station_ids), IoTDevice.deleted_at.is_(None))
    ).all()
    device_map: dict[UUID, list[dict]] = {station_id: [] for station_id in station_ids}
    for device in device_rows:
        health = calculate_device_health(device)
        device_map[device.station_id].append(
            {
                "device_id": device.external_device_id,
                "status": health["status"],
                "firmware_version": device.firmware_version,
                "last_seen_at": health["last_seen_at"],
            }
        )
    latest_readings = (
        select(
            SensorReading.station_id.label("station_id"),
            SensorReading.received_at.label("received_at"),
            SensorReading.tds_probe_voltage_mv.label("probe_voltage_mv"),
            SensorReading.water_temp_c.label("water_temp_c"),
            SensorReading.temperature_valid.label("temperature_valid"),
            SensorReading.sample_source.label("sample_source"),
            func.row_number()
            .over(
                partition_by=SensorReading.station_id,
                order_by=(SensorReading.received_at.desc(), SensorReading.id.desc()),
            )
            .label("row_number"),
        )
        .where(SensorReading.station_id.in_(station_ids))
        .subquery()
    )
    latest_rows = session.execute(
        select(latest_readings).where(latest_readings.c.row_number == 1)
    ).all()
    latest_by_station = {row.station_id: row for row in latest_rows}

    features = []
    for row in rows:
        devices = device_map[row.id]
        counts: dict[str, int] = {}
        for device in devices:
            counts[device["status"]] = counts.get(device["status"], 0) + 1
        aggregated_status = next(iter(counts)) if len(counts) == 1 else "mixed" if counts else "no_devices"
        latest = latest_by_station.get(row.id)
        features.append(
            {
                "type": "Feature",
                "id": str(row.id),
                "geometry": json.loads(row.geometry_json),
                "properties": {
                    "station_id": str(row.id),
                    "station_code": row.station_code,
                    "name": row.name,
                    "coordinate_verification_status": row.coordinate_verification_status,
                    "coordinate_source": row.coordinate_source,
                    "device_count": len(devices),
                    "device_status": aggregated_status,
                    "devices": devices,
                    "latest_observation_at_utc": latest.received_at.isoformat() if latest else None,
                    "latest_tds_probe_voltage_mv": float(latest.probe_voltage_mv) if latest else None,
                    "latest_water_temp_c": (
                        float(latest.water_temp_c)
                        if latest and latest.temperature_valid and latest.water_temp_c is not None
                        else None
                    ),
                    "latest_temperature_valid": latest.temperature_valid if latest else None,
                    "latest_sample_source": latest.sample_source if latest else None,
                },
            }
        )
    return {"type": "FeatureCollection", "features": features, "limit": limit, "offset": offset}
