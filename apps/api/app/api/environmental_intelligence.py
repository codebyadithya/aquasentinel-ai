from __future__ import annotations

import hashlib
import json
import csv
import io
import math
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from geoalchemy2.elements import WKTElement
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import SessionDep, require_roles
from app.core.config import settings
from app.models import (
    AssessmentMethodProfile, AssessmentNarrative, AssessmentRun, CalibrationPoint, EnvironmentalDataset, EnvironmentalImport, FieldSample,
    GroundwaterLevel, IoTDevice, LaboratoryResult, RasterAsset, SamplingCandidate,
    SamplingPlan, SamplingSite, SensorCalibration, StudyArea, User,
)
from app.schemas.environmental_intelligence import (
    AssessmentRunCreate, CalibrationCreate, FieldSampleCreate, GroundwaterLevelCreate,
    LabResultCreate, SamplingPlanCreate, SamplingSiteCreate, SamplingSiteOut,
)
from app.security.sessions import require_csrf
from app.services.environmental_intelligence import GALDIT_FACTORS, GALDIT_WEIGHTS, fit_linear_calibration, readiness_report, water_level_elevation
from app.services.evidence_narrative import EvidenceNarrative, generate_evidence_narrative, provider_status
from app.services.geojson_validation import validate_study_area_geojson

router = APIRouter(prefix="/api/v1", tags=["environmental intelligence"])
Reader = Annotated[User | None, Depends(require_roles("admin", "operator", "viewer"))]
Editor = Annotated[User | None, Depends(require_roles("admin", "operator"))]


def _human(user: User | None) -> User:
    if user is None:
        raise HTTPException(401, "Human application session required")
    return user


@router.get("/field/sites", response_model=list[SamplingSiteOut])
def list_sites(session: SessionDep, user: Reader, limit: int = Query(100, ge=1, le=500), site_type: str | None = None):
    _human(user)
    query = select(SamplingSite).where(SamplingSite.is_active.is_(True)).order_by(SamplingSite.site_code).limit(limit)
    if site_type:
        query = query.where(SamplingSite.site_type == site_type)
    return [SamplingSiteOut.model_validate(row) for row in session.scalars(query)]


@router.get("/field/sites/{site_id}")
def get_site(site_id: UUID, session: SessionDep, user: Reader):
    _human(user)
    row = session.scalar(select(SamplingSite, func.ST_AsGeoJSON(SamplingSite.geometry)).where(SamplingSite.id == site_id, SamplingSite.is_active.is_(True)))
    if row is None:
        raise HTTPException(404, "Sampling site not found")
    site, geometry_json = row
    return {**SamplingSiteOut.model_validate(site).model_dump(mode="json"), "geometry": json.loads(geometry_json) if geometry_json else None, "coordinate_source": site.coordinate_source, "coordinate_source_url": site.coordinate_source_url, "coordinate_method": site.coordinate_method, "coordinate_notes": site.coordinate_notes, "coordinate_verified_at": site.coordinate_verified_at.isoformat() if site.coordinate_verified_at else None, "aquifer_type": site.aquifer_type, "hydraulic_conductivity_m_day": float(site.hydraulic_conductivity_m_day) if site.hydraulic_conductivity_m_day is not None else None, "aquifer_thickness_m": float(site.aquifer_thickness_m) if site.aquifer_thickness_m is not None else None, "hydrogeology_source": site.hydrogeology_source, "hydrogeology_reference": site.hydrogeology_reference, "vertical_datum": site.vertical_datum, "provenance": site.provenance}


@router.post("/field/sites", response_model=SamplingSiteOut, status_code=201)
def create_site(payload: SamplingSiteCreate, request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    user = _human(user)
    if (payload.longitude is None) != (payload.latitude is None):
        raise HTTPException(422, "Longitude and latitude must be supplied together")
    if any((payload.aquifer_type, payload.hydraulic_conductivity_m_day, payload.aquifer_thickness_m)) and not payload.hydrogeology_source:
        raise HTTPException(422, "Hydrogeological values require a named source")
    if payload.site_type in {"groundwater_well", "observation_well", "piezometer"} and payload.aquifer_thickness_m is not None and payload.aquifer_thickness_m <= 0:
        raise HTTPException(422, "Aquifer thickness must be positive")
    site = SamplingSite(
        site_code=payload.site_code.strip(), name=payload.name.strip(), site_type=payload.site_type,
        geometry=WKTElement(f"POINT({payload.longitude} {payload.latitude})", srid=4326) if payload.longitude is not None else None,
        coordinate_status="unverified" if payload.longitude is not None else "not_provided",
        coordinate_source=payload.coordinate_source, coordinate_source_url=payload.coordinate_source_url,
        aquifer_identifier=payload.aquifer_identifier, aquifer_type=payload.aquifer_type,
        hydraulic_conductivity_m_day=payload.hydraulic_conductivity_m_day,
        total_depth_m=payload.total_depth_m, aquifer_thickness_m=payload.aquifer_thickness_m,
        hydrogeology_source=payload.hydrogeology_source, hydrogeology_reference=payload.hydrogeology_reference,
        ground_elevation_m=payload.ground_elevation_m, vertical_datum=payload.vertical_datum,
        construction_details=payload.construction_details,
        provenance={"created_by": str(user.id), "coordinate_status_reason": "Manual entry remains unverified."},
    )
    session.add(site)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "Site code is already registered") from None
    session.refresh(site)
    return SamplingSiteOut.model_validate(site)


@router.post("/field/sites/{site_id}/verify-coordinates")
def verify_site_coordinates(site_id: UUID, payload: dict[str, str], request: Request, session: SessionDep, admin: Annotated[User | None, Depends(require_roles("admin"))]):
    require_csrf(request)
    admin = _human(admin)
    site = session.get(SamplingSite, site_id)
    if site is None or site.geometry is None:
        raise HTTPException(404, "Site with coordinates not found")
    source = payload.get("source", "").strip()
    method = payload.get("method", "").strip()
    note = payload.get("notes", "").strip()
    source_url = payload.get("source_url")
    if len(source) < 3 or len(method) < 8 or len(note) < 8 or (source_url and not source_url.startswith("https://")):
        raise HTTPException(422, "Verification requires a source, method, notes and an HTTPS source URL when supplied")
    site.coordinate_source = source
    site.coordinate_source_url = source_url
    site.coordinate_method = method
    site.coordinate_notes = note
    site.coordinate_status = "verified"
    site.coordinate_verified_by = admin.id
    site.coordinate_verified_at = datetime.now(UTC)
    session.commit()
    return {"site_id": str(site.id), "coordinate_status": site.coordinate_status, "verified_by": str(admin.id), "verified_at": site.coordinate_verified_at.isoformat()}


@router.post("/field/samples", status_code=201)
def create_sample(payload: FieldSampleCreate, request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    user = _human(user)
    site = session.get(SamplingSite, payload.site_id)
    if site is None or not site.is_active:
        raise HTTPException(404, "Active sampling site not found")
    if site.site_type in {"groundwater_well", "observation_well", "piezometer"} and payload.sample_medium != "groundwater":
        raise HTTPException(422, "Groundwater sites accept groundwater samples only")
    if site.site_type in {"surface_water", "estuary", "seawater_reference"} and payload.sample_medium == "groundwater":
        raise HTTPException(422, "Surface-water site cannot be classified as a groundwater sample")
    row = FieldSample(**payload.model_dump(), collected_at=payload.collected_at.astimezone(UTC), collected_by_user_id=user.id)
    session.add(row)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "Sample code already exists or sample is invalid") from None
    session.refresh(row)
    return {"id": str(row.id), "sample_code": row.sample_code, "site_id": str(row.site_id), "sample_medium": row.sample_medium, "collected_at": row.collected_at.isoformat(), "quality_status": row.quality_status}


@router.get("/field/samples")
def list_samples(session: SessionDep, user: Reader, limit: int = Query(100, ge=1, le=500), medium: str | None = None):
    _human(user)
    query = select(FieldSample).where(FieldSample.is_active.is_(True)).order_by(FieldSample.collected_at.desc()).limit(limit)
    if medium:
        query = query.where(FieldSample.sample_medium == medium)
    return [{"id": str(r.id), "sample_code": r.sample_code, "site_id": str(r.site_id), "sample_medium": r.sample_medium, "collected_at": r.collected_at.isoformat(), "quality_status": r.quality_status, "campaign": r.campaign} for r in session.scalars(query)]


@router.get("/field/samples/{sample_id}")
def get_sample(sample_id: UUID, session: SessionDep, user: Reader):
    _human(user)
    row = session.scalar(select(FieldSample).where(FieldSample.id == sample_id, FieldSample.is_active.is_(True)))
    if row is None:
        raise HTTPException(404, "Field sample not found")
    results = session.scalars(select(LaboratoryResult).where(LaboratoryResult.sample_id == row.id).order_by(LaboratoryResult.parameter_code))
    return {"id": str(row.id), "sample_code": row.sample_code, "site_id": str(row.site_id), "sample_medium": row.sample_medium, "collected_at": row.collected_at.isoformat(), "sampling_depth_m": float(row.sampling_depth_m) if row.sampling_depth_m is not None else None, "collection_method": row.collection_method, "campaign": row.campaign, "field_observations": row.field_observations, "notes": row.notes, "laboratory_name": row.laboratory_name, "chain_of_custody": row.chain_of_custody, "quality_status": row.quality_status, "quality_notes": row.quality_notes, "source_reference": row.source_reference, "laboratory_results": [{"id": str(result.id), "parameter_code": result.parameter_code, "value": float(result.value) if result.value is not None else None, "reported_value": result.reported_value, "unit": result.unit, "detection_limit": float(result.detection_limit) if result.detection_limit is not None else None, "qualifier": result.qualifier, "method": result.method, "laboratory": result.laboratory} for result in results]}


@router.post("/field/samples/{sample_id}/review")
def review_field_sample(sample_id: UUID, payload: dict[str, str], request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    user = _human(user)
    sample = session.get(FieldSample, sample_id)
    if sample is None or not sample.is_active:
        raise HTTPException(404, "Active field sample not found")
    decision = payload.get("quality_status")
    notes = payload.get("notes", "").strip()
    if decision not in {"accepted", "flagged", "rejected"} or len(notes) < 8:
        raise HTTPException(422, "Review requires an accepted/flagged/rejected decision and notes")
    sample.quality_status = decision
    sample.quality_reviewed_by_user_id = user.id
    sample.quality_reviewed_at = datetime.now(UTC)
    sample.quality_notes = notes
    session.commit()
    return {"id": str(sample.id), "quality_status": sample.quality_status, "reviewed_at": sample.quality_reviewed_at.isoformat()}


@router.post("/field/lab-results", status_code=201)
def create_lab_result(payload: LabResultCreate, request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    _human(user)
    if session.get(FieldSample, payload.sample_id) is None:
        raise HTTPException(404, "Field sample not found")
    result = LaboratoryResult(**payload.model_dump())
    session.add(result)
    session.commit()
    session.refresh(result)
    return {"id": str(result.id), "sample_id": str(result.sample_id), "parameter_code": result.parameter_code, "value": float(result.value) if result.value is not None else None, "reported_value": result.reported_value, "unit": result.unit, "detection_limit": float(result.detection_limit) if result.detection_limit is not None else None, "qualifier": result.qualifier, "quality_flags": result.quality_flags}


@router.get("/field/lab-results")
def list_lab_results(session: SessionDep, user: Reader, sample_id: UUID | None = None, limit: int = Query(200, ge=1, le=1000)):
    _human(user)
    query = select(LaboratoryResult).order_by(LaboratoryResult.created_at.desc()).limit(limit)
    if sample_id:
        query = query.where(LaboratoryResult.sample_id == sample_id)
    return [{"id": str(r.id), "sample_id": str(r.sample_id), "parameter_code": r.parameter_code, "parameter_name": r.parameter_name, "value": float(r.value) if r.value is not None else None, "reported_value": r.reported_value, "unit": r.unit, "detection_limit": float(r.detection_limit) if r.detection_limit is not None else None, "qualifier": r.qualifier, "laboratory": r.laboratory, "method": r.method} for r in session.scalars(query)]


@router.get("/field/imports/template")
def field_import_template(user: Reader):
    _human(user)
    return Response(content="sample_code,parameter_code,parameter_name,value,unit,measured_at,detection_limit,qualifier,method,laboratory\n", media_type="text/csv", headers={"Content-Disposition": "attachment; filename=aquasentinel-lab-results-template.csv"})


@router.post("/field/imports/preview")
async def preview_lab_import(request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    user = _human(user)
    body = await request.body()
    if len(body) > 15_000:
        raise HTTPException(413, "CSV preview is limited to 15 KB per request")
    try:
        decoded = body.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(decoded))
        required = {"sample_code", "parameter_code", "parameter_name", "value", "unit", "measured_at"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("Required headers: " + ", ".join(sorted(required)))
        rows, errors = [], []
        samples_by_code = {sample.sample_code: sample for sample in session.scalars(select(FieldSample).where(FieldSample.is_active.is_(True)))}
        seen = set()
        for index, raw in enumerate(reader, start=2):
            try:
                code = raw["sample_code"].strip()
                sample = samples_by_code.get(code)
                if sample is None:
                    raise ValueError("Unknown active sample_code")
                value = float(raw["value"]) if raw.get("value", "").strip() else None
                if value is not None and not math.isfinite(value):
                    raise ValueError("value must be finite")
                measured = datetime.fromisoformat(raw["measured_at"].strip().replace("Z", "+00:00"))
                if measured.tzinfo is None:
                    raise ValueError("measured_at must include a timezone")
                record = {"sample_id": str(sample.id), "sample_code": code, "parameter_code": raw["parameter_code"].strip().lower(), "parameter_name": raw["parameter_name"].strip(), "value": value, "unit": raw["unit"].strip(), "measured_at": measured.astimezone(UTC).isoformat(), "detection_limit": float(raw["detection_limit"]) if raw.get("detection_limit", "").strip() else None, "qualifier": raw.get("qualifier") or None, "method": raw.get("method") or None, "laboratory": raw.get("laboratory") or None, "source_value": raw.get("value") or None, "source_unit": raw["unit"].strip()}
                if not record["parameter_code"] or not record["parameter_name"] or not record["unit"]:
                    raise ValueError("parameter code, name, and unit are required")
                fingerprint = json.dumps(record, sort_keys=True)
                if fingerprint in seen:
                    raise ValueError("Duplicate row in this file")
                seen.add(fingerprint)
                rows.append(record)
            except (KeyError, TypeError, ValueError) as exc:
                errors.append({"row": index, "error": str(exc)})
        if len(rows) + len(errors) > 500:
            raise HTTPException(413, "CSV import is limited to 500 rows")
    except UnicodeDecodeError:
        raise HTTPException(422, "CSV must be UTF-8 encoded") from None
    if not rows and not errors:
        raise HTTPException(422, "CSV contains no data rows")
    import_row = EnvironmentalImport(submitted_by_user_id=user.id, source_name=request.headers.get("x-source-name", "Field CSV import")[:240], source_reference=request.headers.get("x-source-reference"), file_checksum=hashlib.sha256(body).hexdigest(), status="previewed", row_count=len(rows)+len(errors), accepted_count=len(rows), rejected_count=len(errors), report={"accepted_rows": rows, "row_errors": errors, "format": "lab-results-csv-v1"})
    session.add(import_row)
    session.commit()
    return {"import_id": str(import_row.id), "status": import_row.status, "accepted_count": import_row.accepted_count, "rejected_count": import_row.rejected_count, "row_errors": errors, "note": "Preview is stored for explicit commit; values and original units are preserved as submitted."}


@router.post("/field/imports/commit")
def commit_lab_import(payload: dict[str, UUID], request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    user = _human(user)
    row = session.scalar(select(EnvironmentalImport).where(EnvironmentalImport.id == payload.get("import_id"), EnvironmentalImport.submitted_by_user_id == user.id))
    if row is None:
        raise HTTPException(404, "Import preview not found")
    if row.status == "committed":
        return {"import_id": str(row.id), "status": row.status, "accepted_count": row.accepted_count, "duplicate_count": row.report.get("duplicate_count", 0)}
    if row.status != "previewed":
        raise HTTPException(409, "Import preview is not eligible for commit")
    imported, duplicates = 0, 0
    for item in row.report.get("accepted_rows", []):
        exists = session.scalar(select(LaboratoryResult.id).where(LaboratoryResult.sample_id == UUID(item["sample_id"]), LaboratoryResult.parameter_code == item["parameter_code"], LaboratoryResult.value == item["value"], LaboratoryResult.unit == item["unit"], LaboratoryResult.measured_at == datetime.fromisoformat(item["measured_at"])))
        if exists:
            duplicates += 1
            continue
        session.add(LaboratoryResult(sample_id=UUID(item["sample_id"]), parameter_code=item["parameter_code"], parameter_name=item["parameter_name"], value=item["value"], reported_value=item["source_value"], unit=item["unit"], detection_limit=item["detection_limit"], qualifier=item["qualifier"], method=item["method"], laboratory=item["laboratory"], measured_at=datetime.fromisoformat(item["measured_at"]), source_value=item["source_value"], source_unit=item["source_unit"], source_metadata={"import_id": str(row.id), "checksum": row.file_checksum}))
        imported += 1
    row.status = "committed"
    row.accepted_count = imported
    row.report = {**row.report, "duplicate_count": duplicates, "committed_at": datetime.now(UTC).isoformat()}
    session.commit()
    return {"import_id": str(row.id), "status": row.status, "accepted_count": imported, "duplicate_count": duplicates, "rejected_count": row.rejected_count}


@router.get("/field/imports")
def list_field_imports(session: SessionDep, user: Reader, limit: int = Query(50, ge=1, le=200)):
    _human(user)
    query = select(EnvironmentalImport).order_by(EnvironmentalImport.created_at.desc()).limit(limit)
    return [{"id": str(r.id), "source_name": r.source_name, "source_reference": r.source_reference, "file_checksum": r.file_checksum, "status": r.status, "row_count": r.row_count, "accepted_count": r.accepted_count, "rejected_count": r.rejected_count, "created_at": r.created_at.isoformat()} for r in session.scalars(query)]


@router.get("/field/groundwater-levels")
def list_groundwater_levels(session: SessionDep, user: Reader, limit: int = Query(200, ge=1, le=1000)):
    _human(user)
    return [{"id": str(r.id), "site_id": str(r.site_id), "measured_at": r.measured_at.isoformat(), "depth_to_water_m": float(r.depth_to_water_m) if r.depth_to_water_m is not None else None, "water_level_elevation_m": float(r.water_level_elevation_m) if r.water_level_elevation_m is not None else None, "vertical_datum": r.vertical_datum, "quality_status": r.quality_status} for r in session.scalars(select(GroundwaterLevel).order_by(GroundwaterLevel.measured_at.desc()).limit(limit))]


@router.post("/field/groundwater-levels", status_code=201)
def create_groundwater_level(payload: GroundwaterLevelCreate, request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    user = _human(user)
    site = session.get(SamplingSite, payload.site_id)
    if site is None or site.site_type not in {"groundwater_well", "observation_well", "piezometer"}:
        raise HTTPException(422, "A groundwater well or observation site is required")
    if payload.measuring_point_elevation_m is not None and not payload.vertical_datum:
        raise HTTPException(422, "A vertical datum is required when measuring-point elevation is supplied")
    head = water_level_elevation(payload.measuring_point_elevation_m, payload.depth_to_water_m, payload.vertical_datum)
    row = GroundwaterLevel(site_id=site.id, measured_at=payload.measured_at.astimezone(UTC), depth_to_water_m=payload.depth_to_water_m, measuring_point=payload.measuring_point, measuring_point_elevation_m=payload.measuring_point_elevation_m, vertical_datum=payload.vertical_datum, water_level_elevation_m=head, measurement_method=payload.measurement_method, source_reference=payload.source_reference, measured_by_user_id=user.id)
    session.add(row)
    session.commit()
    session.refresh(row)
    return {"id": str(row.id), "site_id": str(row.site_id), "measured_at": row.measured_at.isoformat(), "depth_to_water_m": float(row.depth_to_water_m) if row.depth_to_water_m is not None else None, "water_level_elevation_m": float(row.water_level_elevation_m) if row.water_level_elevation_m is not None else None, "vertical_datum": row.vertical_datum, "quality_status": row.quality_status}


@router.post("/field/groundwater-levels/{observation_id}/review")
def review_groundwater_level(observation_id: UUID, payload: dict[str, str], request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    user = _human(user)
    row = session.get(GroundwaterLevel, observation_id)
    if row is None:
        raise HTTPException(404, "Groundwater-level observation not found")
    decision = payload.get("quality_status")
    notes = payload.get("notes", "").strip()
    if decision not in {"accepted", "flagged", "rejected"} or len(notes) < 8:
        raise HTTPException(422, "Review requires an accepted/flagged/rejected decision and notes")
    row.quality_status = decision
    row.quality_reviewed_by_user_id = user.id
    row.quality_reviewed_at = datetime.now(UTC)
    row.quality_notes = notes
    session.commit()
    return {"id": str(row.id), "quality_status": row.quality_status, "reviewed_at": row.quality_reviewed_at.isoformat()}


@router.post("/calibrations", status_code=201)
def propose_calibration(payload: CalibrationCreate, request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    user = _human(user)
    device = session.get(IoTDevice, payload.device_id)
    if device is None or device.status != "active":
        raise HTTPException(404, "Active sensor device not found")
    points = payload.points
    if len({point.raw_voltage_mv for point in points}) < 2:
        raise HTTPException(422, "Calibration points require at least two distinct probe voltages")
    xs = [point.raw_voltage_mv for point in points]
    ys = [point.reference_conductivity_us_cm for point in points]
    fit = fit_linear_calibration(list(zip(xs, ys, strict=True)))
    slope, intercept = fit["slope"], fit["intercept"]
    version = (session.scalar(select(func.max(SensorCalibration.version)).where(SensorCalibration.device_id == device.id)) or 0) + 1
    record = SensorCalibration(device_id=device.id, version=version, sensor_model=payload.sensor_model, manufacturer=payload.manufacturer, calibrated_at=payload.calibrated_at.astimezone(UTC), method=payload.method, reference_instrument=payload.reference_instrument, reference_standard=payload.reference_standard, equation={"method": "least_squares_linear_proposal", "output": "reference_conductivity_us_cm_only", "slope_us_cm_per_mv": slope, "intercept_us_cm": intercept, "reference_temperature_method": payload.reference_temperature_method}, diagnostics={"point_count": len(xs), "residual_rmse": fit["rmse"], "residuals_us_cm": fit["residuals"]}, operating_range={"raw_voltage_mv": [min(xs), max(xs)], "reference_conductivity_us_cm": [min(ys), max(ys)]}, status="proposed", created_by_user_id=user.id)
    session.add(record)
    session.flush()
    for point in points:
        session.add(CalibrationPoint(calibration_id=record.id, raw_voltage_mv=point.raw_voltage_mv, reference_conductivity_us_cm=point.reference_conductivity_us_cm, reference_temperature_c=point.reference_temperature_c, measured_at=point.measured_at.astimezone(UTC), details=point.details))
    session.commit()
    return {"id": str(record.id), "device_id": str(record.device_id), "version": record.version, "status": record.status, "equation": record.equation, "diagnostics": record.diagnostics, "warning": "Proposal only. Administrator review is required; no historical voltage is rewritten and temperature compensation is not included."}


@router.get("/calibrations")
def list_calibrations(session: SessionDep, user: Reader, device_id: UUID | None = None):
    _human(user)
    query = select(SensorCalibration).order_by(SensorCalibration.created_at.desc()).limit(200)
    if device_id:
        query = query.where(SensorCalibration.device_id == device_id)
    return [{"id": str(r.id), "device_id": str(r.device_id), "version": r.version, "sensor_model": r.sensor_model, "status": r.status, "calibrated_at": r.calibrated_at.isoformat(), "equation": r.equation, "diagnostics": r.diagnostics} for r in session.scalars(query)]


@router.get("/devices/{device_id}/calibrations")
def list_device_calibrations(device_id: UUID, session: SessionDep, user: Reader):
    return list_calibrations(session, user, device_id)


@router.post("/calibrations/{calibration_id}/review")
def review_calibration(calibration_id: UUID, payload: dict[str, str], request: Request, session: SessionDep, admin: Annotated[User | None, Depends(require_roles("admin"))]):
    require_csrf(request)
    admin = _human(admin)
    record = session.get(SensorCalibration, calibration_id)
    if record is None:
        raise HTTPException(404, "Calibration proposal not found")
    decision = payload.get("status")
    if decision not in {"approved", "rejected"} or len(payload.get("review_notes", "").strip()) < 10:
        raise HTTPException(422, "Provide approved/rejected status and review notes")
    record.status = decision
    record.reviewed_by_user_id = admin.id
    record.reviewed_at = datetime.now(UTC)
    record.review_notes = payload["review_notes"]
    session.commit()
    return {"id": str(record.id), "status": record.status, "reviewed_at": record.reviewed_at.isoformat(), "warning": "Recorded review does not temperature-compensate or rewrite sensor readings."}


@router.get("/assessments/readiness")
def assessment_readiness(session: SessionDep, user: Reader):
    _human(user)
    area = session.scalar(select(StudyArea).where(StudyArea.is_active.is_(True)))
    verified_gw = session.scalar(select(func.count()).select_from(SamplingSite).where(SamplingSite.is_active.is_(True), SamplingSite.coordinate_status == "verified", SamplingSite.site_type.in_(["groundwater_well", "observation_well", "piezometer"]))) or 0
    gw_types = ["groundwater_well", "observation_well", "piezometer"]
    aqua = session.scalar(select(func.count()).select_from(SamplingSite).where(SamplingSite.aquifer_type.is_not(None), SamplingSite.hydrogeology_source.is_not(None), SamplingSite.is_active.is_(True), SamplingSite.site_type.in_(gw_types))) or 0
    conductivity = session.scalar(select(func.count()).select_from(SamplingSite).where(SamplingSite.hydraulic_conductivity_m_day.is_not(None), SamplingSite.hydrogeology_source.is_not(None), SamplingSite.is_active.is_(True), SamplingSite.site_type.in_(gw_types))) or 0
    thickness = session.scalar(select(func.count()).select_from(SamplingSite).where(SamplingSite.aquifer_thickness_m.is_not(None), SamplingSite.hydrogeology_source.is_not(None), SamplingSite.is_active.is_(True), SamplingSite.site_type.in_(gw_types))) or 0
    chemistry = session.scalar(select(func.count(func.distinct(FieldSample.id))).select_from(LaboratoryResult).join(FieldSample).where(FieldSample.is_active.is_(True), FieldSample.sample_medium == "groundwater", LaboratoryResult.value.is_not(None), LaboratoryResult.parameter_code.in_(["chloride", "cl"]), FieldSample.quality_status == "accepted")) or 0
    samples = session.scalar(select(func.count()).select_from(FieldSample).where(FieldSample.is_active.is_(True))) or 0
    levels = session.scalar(select(func.count()).select_from(GroundwaterLevel).where(GroundwaterLevel.water_level_elevation_m.is_not(None), GroundwaterLevel.vertical_datum.is_not(None), GroundwaterLevel.quality_status == "accepted")) or 0
    raster = session.scalar(select(func.count()).select_from(RasterAsset).where(RasterAsset.is_active.is_(True), RasterAsset.deleted_at.is_(None))) or 0
    environmental = session.scalar(select(func.count()).select_from(EnvironmentalDataset).where(EnvironmentalDataset.is_active.is_(True))) or 0
    dependencies = {"rasterio": _module_available("rasterio"), "pyproj": _module_available("pyproj"), "snap_gpt": bool(settings.snap_gpt_path)}
    return readiness_report(study_area={"exists": area is not None, "verified": bool(area and area.verification_status == "verified"), "verified_shoreline": False, "detail": "No active verified area/shoreline is currently configured." if area is None or area.verification_status != "verified" else "Active area is present; a verified shoreline is still required separately."}, sites={"verified_groundwater": verified_gw, "aquifer_type": aqua, "hydraulic_conductivity": conductivity, "aquifer_thickness": thickness}, samples=samples, chemistry=chemistry, groundwater_levels=levels, assets={"satellite": raster}, environmental={"count": environmental}, processing_dependencies=dependencies)


def _module_available(name: str) -> bool:
    from importlib.util import find_spec
    return find_spec(name) is not None


@router.get("/assessments/methods")
def assessment_methods(session: SessionDep, user: Reader):
    _human(user)
    return [{"method_id": "galdit", "version": "reference-1", "name": "GALDIT-based coastal-aquifer susceptibility screening", "scientific_reference": "Chachadi & Lobo-Ferreira; see docs/assessment/galdit-methodology.md", "factors": GALDIT_FACTORS, "weights": GALDIT_WEIGHTS, "rating_classes": {}, "approval_status": "unapproved", "execution_allowed": False, "reason": "Local factor rating classes and geographic applicability have not been approved."}]


@router.post("/assessments/methods", status_code=201)
def create_method_profile(payload: dict[str, Any], request: Request, session: SessionDep, admin: Annotated[User | None, Depends(require_roles("admin"))]):
    require_csrf(request)
    admin = _human(admin)
    weights = payload.get("weights")
    ratings = payload.get("rating_classes")
    if not isinstance(weights, dict) or set(weights) != set(GALDIT_FACTORS) or any(not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0 for v in weights.values()):
        raise HTTPException(422, "Provide positive numeric weights for all GALDIT factors G/A/L/D/I/T")
    if not isinstance(ratings, dict) or set(ratings) != set(GALDIT_FACTORS) or any(not isinstance(v, list) or not v for v in ratings.values()):
        raise HTTPException(422, "Provide reviewed rating classes and definitions for all six GALDIT factors")
    if len(payload.get("scientific_reference", "").strip()) < 12 or len(payload.get("applicable_scope", "").strip()) < 12 or len(payload.get("rationale", "").strip()) < 20:
        raise HTTPException(422, "A source, applicable geographic scope and documented adaptation rationale are required")
    latest = session.scalar(select(AssessmentMethodProfile).where(AssessmentMethodProfile.method_id == "galdit").order_by(AssessmentMethodProfile.created_at.desc()))
    version = str(int(latest.version.split(".")[0]) + 1) if latest and latest.version.split(".")[0].isdigit() else "1"
    profile = AssessmentMethodProfile(method_id="galdit", version=version, name="GALDIT coastal-aquifer screening profile", scientific_reference=payload["scientific_reference"], factor_definitions=payload.get("factor_definitions", GALDIT_FACTORS), weights=weights, rating_classes=ratings, configuration={"applicable_scope": payload["applicable_scope"], "adaptation_rationale": payload["rationale"], "units": payload.get("units", {})}, approval_status="unapproved")
    session.add(profile)
    session.commit()
    return {"id": str(profile.id), "method_id": profile.method_id, "version": profile.version, "approval_status": profile.approval_status, "detail": "New immutable version created. An administrator review action is still required."}


@router.post("/assessments/methods/{profile_id}/approve")
def approve_method_profile(profile_id: UUID, payload: dict[str, str], request: Request, session: SessionDep, admin: Annotated[User | None, Depends(require_roles("admin"))]):
    require_csrf(request)
    admin = _human(admin)
    profile = session.get(AssessmentMethodProfile, profile_id)
    if profile is None:
        raise HTTPException(404, "Method profile not found")
    scope = payload.get("approved_scope", "").strip()
    note = payload.get("review_note", "").strip()
    if len(scope) < 10 or len(note) < 20:
        raise HTTPException(422, "Approval requires geographic scope and documented review notes")
    profile.approval_status = "approved"
    profile.approved_by_user_id = admin.id
    profile.approved_at = datetime.now(UTC)
    profile.approved_scope = scope
    profile.configuration = {**profile.configuration, "approval_review_note": note}
    session.commit()
    return {"id": str(profile.id), "version": profile.version, "approval_status": profile.approval_status, "approved_at": profile.approved_at.isoformat(), "warning": "Administrative review is not independent scientific validation."}


@router.post("/assessments/runs", status_code=202)
def submit_assessment(payload: AssessmentRunCreate, request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    _human(user)
    report = assessment_readiness(session, user)
    aoi = payload.aoi
    validate_study_area_geojson(aoi)
    profile = session.scalar(select(AssessmentMethodProfile).where(AssessmentMethodProfile.method_id == "galdit").order_by(AssessmentMethodProfile.created_at.desc()))
    if profile is None:
        profile = AssessmentMethodProfile(method_id="galdit", version="reference-1", name="GALDIT reference profile (unapproved)", scientific_reference="Chachadi & Lobo-Ferreira; see methodology documentation", factor_definitions=GALDIT_FACTORS, weights=GALDIT_WEIGHTS, rating_classes={}, configuration={"local_rating_classes": "not configured"}, approval_status="unapproved")
        session.add(profile)
        session.flush()
    key = hashlib.sha256(json.dumps({"user": str(user.id), "aoi": aoi}, sort_keys=True).encode()).hexdigest()
    existing = session.scalar(select(AssessmentRun).where(AssessmentRun.idempotency_key == key))
    if existing:
        return {"id": str(existing.id), "status": existing.status, "readiness": existing.readiness_report}
    missing = report["galdit"]["missing_factors"]
    eligible = not missing and profile.approval_status == "approved"
    run = AssessmentRun(submitted_by_user_id=user.id, method_profile_id=profile.id, status="blocked_dependency" if eligible else "not_assessable", stage="readiness", progress_percent=0, aoi_snapshot={"geojson": aoi, "crs": "EPSG:4326", "source": "temporary_explicit_geojson"}, selected_inputs={}, readiness_report=report, parameters={"method_id": "galdit", "profile_version": profile.version}, results={}, provenance={"input_ids": []}, validation_status="not_independently_validated", error_detail="Missing required inputs or unapproved method profile." if not eligible else "Inputs/profile passed readiness, but a reproducible raster/per-site GALDIT execution worker is not implemented; no score was calculated.", idempotency_key=key)
    session.add(run)
    session.commit()
    return {"id": str(run.id), "status": run.status, "readiness": report, "detail": run.error_detail}


@router.get("/assessments/runs")
def list_assessment_runs(session: SessionDep, user: Reader, limit: int = Query(50, ge=1, le=200)):
    _human(user)
    return [{"id": str(r.id), "status": r.status, "stage": r.stage, "validation_status": r.validation_status, "created_at": r.created_at.isoformat(), "method": r.parameters} for r in session.scalars(select(AssessmentRun).order_by(AssessmentRun.created_at.desc()).limit(limit))]


@router.get("/assessments/runs/{run_id}")
def get_assessment_run(run_id: UUID, session: SessionDep, user: Reader):
    _human(user)
    r = session.get(AssessmentRun, run_id)
    if r is None:
        raise HTTPException(404, "Assessment run not found")
    return {"id": str(r.id), "status": r.status, "stage": r.stage, "progress_percent": r.progress_percent, "parameters": r.parameters, "readiness": r.readiness_report, "results": r.results, "provenance": r.provenance, "validation_status": r.validation_status, "error_detail": r.error_detail, "created_at": r.created_at.isoformat()}


@router.get("/assessments/runs/{run_id}/results")
def assessment_run_results(run_id: UUID, session: SessionDep, user: Reader):
    result = get_assessment_run(run_id, session, user)
    return {"id": result["id"], "status": result["status"], "results": result["results"], "readiness": result["readiness"]}


@router.get("/assessments/runs/{run_id}/provenance")
def assessment_run_provenance(run_id: UUID, session: SessionDep, user: Reader):
    result = get_assessment_run(run_id, session, user)
    return {"id": result["id"], "provenance": result["provenance"], "selected_inputs": result["readiness"]}


@router.post("/sampling-plans", status_code=201)
def create_sampling_plan(payload: SamplingPlanCreate, request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    user = _human(user)
    aoi_json = payload.aoi_geojson
    verification_status = "unverified"
    if payload.aoi_source == "configured_study_area":
        active_row = session.execute(select(StudyArea, func.ST_AsGeoJSON(StudyArea.geometry)).where(StudyArea.is_active.is_(True), StudyArea.verification_status == "verified")).one_or_none()
        active = active_row[0] if active_row else None
        if active is None:
            raise HTTPException(409, "No active verified study area is configured")
        aoi_json = {"type": "Feature", "geometry": json.loads(active_row[1]), "properties": {"study_area_id": str(active.id), "verification_status": active.verification_status}}
        verification_status = active.verification_status
    validate_study_area_geojson(aoi_json)
    parent = session.get(SamplingPlan, payload.parent_plan_id) if payload.parent_plan_id else None
    if payload.parent_plan_id and (parent is None or parent.created_by_user_id != user.id):
        raise HTTPException(404, "Previous sampling-plan version not found")
    row = SamplingPlan(created_by_user_id=user.id, version=(parent.version + 1 if parent else 1), parent_plan_id=parent.id if parent else None, aoi_snapshot={"geojson": aoi_json, "crs": "EPSG:4326", "source": payload.aoi_source, "source_description": payload.source_description, "verification_status": verification_status}, method="coverage_gap_v1", parameters={"candidate_count": payload.candidate_count, "minimum_separation_m": payload.minimum_separation_m, "site_categories": payload.site_categories}, evidence_snapshot={}, status="draft")
    session.add(row)
    session.commit()
    session.refresh(row)
    return {"id": str(row.id), "version": row.version, "status": row.status, "method": row.method, "aoi_snapshot": row.aoi_snapshot, "parameters": row.parameters}


@router.post("/sampling-plans/{plan_id}/generate", status_code=202)
def generate_sampling_candidates(plan_id: UUID, request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    _human(user)
    plan = session.get(SamplingPlan, plan_id)
    if plan is None:
        raise HTTPException(404, "Sampling plan not found")
    if session.scalar(select(func.count()).select_from(SamplingCandidate).where(SamplingCandidate.plan_id == plan.id)):
        raise HTTPException(409, "This plan version already has candidates. Create a child version to preserve the prior ranking.")
    try:
        import pyproj
    except ImportError:
        plan.status = "blocked_dependency"
        session.commit()
        raise HTTPException(503, detail={"code": "blocked_dependency", "message": "pyproj is required for projected-distance candidate spacing; no candidates were generated."}) from None
    geometry = validate_study_area_geojson(plan.aoi_snapshot["geojson"])
    if geometry.is_empty or not geometry.is_valid:
        raise HTTPException(422, "Sampling plan AOI is invalid")
    lon, lat = geometry.centroid.x, geometry.centroid.y
    zone = max(1, min(60, int((lon + 180) // 6) + 1))
    epsg = (32600 if lat >= 0 else 32700) + zone
    to_projected = pyproj.Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True).transform
    to_geographic = pyproj.Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True).transform
    projected = __import__("shapely.ops", fromlist=["transform"]).transform(to_projected, geometry)
    if projected.area / 1_000_000 > settings.aquasentinel_max_processing_area_km2:
        raise HTTPException(413, "Sampling AOI exceeds the configured processing-area limit")
    minx, miny, maxx, maxy = projected.bounds
    step = int(plan.parameters["minimum_separation_m"])
    groundwater = plan.parameters["site_categories"]
    sites = list(session.scalars(select(SamplingSite).where(SamplingSite.is_active.is_(True), SamplingSite.coordinate_status == "verified", SamplingSite.geometry.is_not(None), SamplingSite.site_type.in_(groundwater))))
    site_geoms_json = session.execute(select(SamplingSite.id, func.ST_AsGeoJSON(SamplingSite.geometry)).where(SamplingSite.id.in_([s.id for s in sites]))).all() if sites else []
    site_points = [(str(sid), __import__("shapely.geometry", fromlist=["shape"]).shape(json.loads(gj))) for sid, gj in site_geoms_json if gj]
    site_projected = [(sid, __import__("shapely.ops", fromlist=["transform"]).transform(to_projected, pt)) for sid, pt in site_points]
    generated = []
    row_no = 0
    visited = 0
    max_grid_nodes = 100_000
    y = miny + step / 2
    while y < maxy and len(generated) < plan.parameters["candidate_count"] * 12 and visited < max_grid_nodes:
        x = minx + step / 2 + (step / 2 if row_no % 2 else 0)
        while x < maxx and len(generated) < plan.parameters["candidate_count"] * 12 and visited < max_grid_nodes:
            visited += 1
            point = __import__("shapely.geometry", fromlist=["Point"]).Point(x, y)
            if projected.covers(point) and all(point.distance(existing) >= step for _, existing in site_projected):
                generated.append((point, site_projected))
            x += step
        y += step * 0.8660254
        row_no += 1
    # Rank only by observed verified groundwater-site coverage gap.
    ranked = sorted(generated, key=lambda pair: min((pair[0].distance(p) for _, p in site_projected), default=float("inf")), reverse=True)
    candidates = []
    candidate_outputs = []
    for rank, (pt, known) in enumerate(ranked[:plan.parameters["candidate_count"]], 1):
        nearest = min((pt.distance(site) for _, site in known), default=None)
        geographic = __import__("shapely.ops", fromlist=["transform"]).transform(to_geographic, pt)
        candidate = SamplingCandidate(plan_id=plan.id, geometry=WKTElement(f"POINT({geographic.x} {geographic.y})", srid=4326), candidate_type="groundwater_survey_candidate", rank=rank, nearest_verified_site_distance_m=nearest, nearby_site_count=sum(pt.distance(site) <= step * 2 for _, site in known), criteria={"coverage_gap_distance_m": nearest, "ranking": "descending distance from nearest verified groundwater sampling site"}, evidence_sources=[sid for sid, _ in known], explanation="Proposed survey candidate ranked by verified groundwater-site coverage gap only. This is not a confirmed well, accessible site, contamination location, or hazard score.", limitations=["Candidate coordinates require field and land-access verification.", "No validated hydrography/land mask was used; water/land suitability is unknown.", "Coverage-only ranking does not estimate intrusion susceptibility."], required_field_actions=["Verify physical site and land permission.", "Confirm safe access and whether a suitable well exists.", "Collect groundwater level with documented reference datum and laboratory chemistry."], status="awaiting_field_verification")
        session.add(candidate)
        candidates.append(candidate)
        candidate_outputs.append({"rank": rank, "longitude": geographic.x, "latitude": geographic.y, "nearest_verified_site_distance_m": nearest, "explanation": candidate.explanation, "limitations": candidate.limitations, "required_field_actions": candidate.required_field_actions, "status": candidate.status})
    plan.status = "generated" if candidates else "no_candidates"
    plan.evidence_snapshot = {"verified_groundwater_site_ids": [sid for sid, _ in site_projected], "candidate_count": len(candidates), "projection_epsg": epsg, "ranking_method": "coverage_gap_v1", "inputs": "Verified groundwater sample sites only"}
    session.commit()
    session.flush()
    for candidate, output in zip(candidates, candidate_outputs, strict=True):
        output["id"] = str(candidate.id)
    return {"plan_id": str(plan.id), "status": plan.status, "projection_epsg": epsg, "grid_nodes_examined": visited, "candidate_shortfall": max(0, plan.parameters["candidate_count"] - len(candidate_outputs)), "candidates": candidate_outputs, "limitations": ["No hydrography/land mask was available for excluding ocean or surface-water locations.", "Every candidate requires physical verification.", "Candidate count can be below the requested count when the AOI/spacing is restrictive or the computation bound is reached."]}


@router.get("/sampling-plans")
def list_sampling_plans(session: SessionDep, user: Reader, limit: int = Query(50, ge=1, le=200)):
    _human(user)
    return [{"id": str(p.id), "version": p.version, "method": p.method, "status": p.status, "created_at": p.created_at.isoformat(), "parameters": p.parameters, "aoi_snapshot": p.aoi_snapshot} for p in session.scalars(select(SamplingPlan).order_by(SamplingPlan.created_at.desc()).limit(limit))]


@router.get("/sampling-plans/{plan_id}/candidates")
def list_candidates(plan_id: UUID, session: SessionDep, user: Reader):
    _human(user)
    if session.get(SamplingPlan, plan_id) is None:
        raise HTTPException(404, "Sampling plan not found")
    rows = session.execute(select(SamplingCandidate, func.ST_AsGeoJSON(SamplingCandidate.geometry)).where(SamplingCandidate.plan_id == plan_id).order_by(SamplingCandidate.rank)).all()
    return [{"id": str(c.id), "rank": c.rank, "geometry": json.loads(g), "candidate_type": c.candidate_type, "nearest_verified_site_distance_m": float(c.nearest_verified_site_distance_m) if c.nearest_verified_site_distance_m is not None else None, "nearby_site_count": c.nearby_site_count, "criteria": c.criteria, "explanation": c.explanation, "limitations": c.limitations, "required_field_actions": c.required_field_actions, "status": c.status} for c, g in rows]


@router.get("/sampling-plans/{plan_id}/compare")
def compare_sampling_plans(plan_id: UUID, other_plan_id: UUID, session: SessionDep, user: Reader):
    _human(user)
    first, second = session.get(SamplingPlan, plan_id), session.get(SamplingPlan, other_plan_id)
    if first is None or second is None or (first.parent_plan_id != second.id and second.parent_plan_id != first.id):
        raise HTTPException(404, "Related sampling-plan versions not found")
    first_rows = list_candidates(first.id, session, user)
    second_rows = list_candidates(second.id, session, user)
    return {"older_plan_id": str(first.id), "newer_plan_id": str(second.id), "older_evidence": first.evidence_snapshot, "newer_evidence": second.evidence_snapshot, "older_candidate_count": len(first_rows), "newer_candidate_count": len(second_rows), "older_candidates": first_rows, "newer_candidates": second_rows, "interpretation": "Plan versions preserve their own evidence snapshots; candidate locations are proposals and should not be compared as observed environmental change."}


@router.patch("/sampling-plans/{plan_id}/candidates/{candidate_id}")
def update_candidate(plan_id: UUID, candidate_id: UUID, payload: dict[str, str], request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    _human(user)
    allowed = {"approved", "rejected", "awaiting_field_verification", "field_accessible", "existing_accessible_site_confirmed", "sample_collected"}
    if payload.get("status") not in allowed:
        raise HTTPException(422, "Unsupported candidate status")
    row = session.scalar(select(SamplingCandidate).where(SamplingCandidate.id == candidate_id, SamplingCandidate.plan_id == plan_id))
    if row is None:
        raise HTTPException(404, "Candidate not found")
    if payload["status"] in {"field_accessible", "existing_accessible_site_confirmed", "sample_collected"} and len(payload.get("review_note", "").strip()) < 10:
        raise HTTPException(422, "Field outcomes require a substantive verification note")
    row.status = payload["status"]
    row.review_note = payload.get("review_note")
    session.commit()
    return {"id": str(row.id), "status": row.status, "review_note": row.review_note}


@router.get("/ai/status")
def ai_status(user: Reader):
    _human(user)
    return provider_status()


@router.post("/assessments/runs/{run_id}/ai-analysis")
async def ai_analysis(run_id: UUID, request: Request, session: SessionDep, user: Editor):
    require_csrf(request)
    _human(user)
    run = session.get(AssessmentRun, run_id)
    if run is None:
        raise HTTPException(404, "Assessment run not found")
    evidence = {"run_id": str(run.id), "readiness": run.readiness_report, "results": run.results, "provenance": run.provenance, "evidence_ids": list(run.provenance.get("input_ids", []))}
    status = provider_status()
    provider = settings.ai_provider if status["available"] else "deterministic"
    try:
        if status["available"]:
            narrative = await generate_evidence_narrative(evidence)
        else:
            missing = run.readiness_report.get("galdit", {}).get("missing_factors", [])
            narrative = EvidenceNarrative(
                executive_summary="This record is not eligible for a GALDIT calculation based on its saved readiness snapshot.",
                findings=[],
                interpretation_uncertainty=["No numeric screening result was calculated."],
                data_gaps=missing or run.readiness_report.get("known_limitations", []),
                field_actions=["Collect sourced hydrogeological parameters and quality-controlled repeated groundwater chemistry."],
                limitations=["Deterministic readiness explanation; no language model was called."],
                unsupported_questions=["The saved evidence does not support a claim of salinity or seawater intrusion."],
            )
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from None
    except Exception:
        raise HTTPException(502, "Evidence narrative provider failed or returned invalid structured output") from None
    record = AssessmentNarrative(assessment_run_id=run.id, provider=provider, model=settings.openai_model if provider == "openai" else None, prompt_version="task09-v1", evidence_snapshot=evidence, narrative=narrative.model_dump())
    session.add(record)
    session.commit()
    return {"id": str(record.id), "provider": provider, "model": settings.openai_model if provider == "openai" else None, "provider_status": status, "prompt_version": "task09-v1", "evidence_snapshot": evidence, "narrative": narrative.model_dump(), "generated_at": record.generated_at.isoformat()}


@router.get("/assessments/runs/{run_id}/explanation")
def latest_explanation(run_id: UUID, session: SessionDep, user: Reader):
    _human(user)
    if session.get(AssessmentRun, run_id) is None:
        raise HTTPException(404, "Assessment run not found")
    record = session.scalar(select(AssessmentNarrative).where(AssessmentNarrative.assessment_run_id == run_id).order_by(AssessmentNarrative.generated_at.desc()).limit(1))
    if record is None:
        return {"available": False, "provider": provider_status(), "detail": "No narrative has been generated for this evidence snapshot."}
    return {"available": True, "provider": record.provider, "model": record.model, "generated_at": record.generated_at.isoformat(), "evidence_snapshot": record.evidence_snapshot, "narrative": record.narrative}
