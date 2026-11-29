"""Field evidence and explainable decision-support records (Task 09)."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from geoalchemy2 import Geometry
from geoalchemy2.elements import WKBElement
from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, JSON,
    Numeric, String, Text, UniqueConstraint, Uuid, func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin

JsonDocument = JSON().with_variant(JSONB, "postgresql")


class SamplingSite(TimestampMixin, Base):
    __tablename__ = "sampling_sites"
    __table_args__ = (
        CheckConstraint("site_type IN ('groundwater_well','observation_well','piezometer','surface_water','estuary','seawater_reference','other')", name="site_type_allowed"),
        CheckConstraint("coordinate_status IN ('unverified','verified','not_provided')", name="coordinate_status_allowed"),
        CheckConstraint("coordinate_status <> 'verified' OR (geometry IS NOT NULL AND coordinate_source IS NOT NULL AND coordinate_verified_by IS NOT NULL AND coordinate_verified_at IS NOT NULL)", name="verified_coordinate_has_provenance"),
        CheckConstraint("total_depth_m IS NULL OR total_depth_m > 0", name="depth_positive"),
        CheckConstraint("screen_top_m IS NULL OR screen_top_m >= 0", name="screen_top_nonnegative"),
        CheckConstraint("screen_bottom_m IS NULL OR screen_bottom_m >= 0", name="screen_bottom_nonnegative"),
        Index("ix_sampling_sites_geometry_gist", "geometry", postgresql_using="gist"),
        Index("ix_sampling_sites_type_active", "site_type", "is_active"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    site_code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    site_type: Mapped[str] = mapped_column(String(32), nullable=False)
    geometry: Mapped[WKBElement | None] = mapped_column(Geometry("POINT", srid=4326, spatial_index=False))
    coordinate_status: Mapped[str] = mapped_column(String(20), nullable=False, default="not_provided", server_default="not_provided")
    coordinate_source: Mapped[str | None] = mapped_column(String(300))
    coordinate_source_url: Mapped[str | None] = mapped_column(String(1000))
    coordinate_method: Mapped[str | None] = mapped_column(Text)
    coordinate_notes: Mapped[str | None] = mapped_column(Text)
    coordinate_verified_by: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    coordinate_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    monitoring_station_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("monitoring_stations.id", ondelete="SET NULL"))
    aquifer_identifier: Mapped[str | None] = mapped_column(String(240))
    aquifer_type: Mapped[str | None] = mapped_column(String(160))
    hydraulic_conductivity_m_day: Mapped[Decimal | None] = mapped_column(Numeric(14, 6))
    aquifer_thickness_m: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    hydrogeology_source: Mapped[str | None] = mapped_column(String(300))
    hydrogeology_reference: Mapped[str | None] = mapped_column(String(1000))
    total_depth_m: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    casing_diameter_mm: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    screen_top_m: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    screen_bottom_m: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    ground_elevation_m: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    vertical_datum: Mapped[str | None] = mapped_column(String(160))
    construction_details: Mapped[str | None] = mapped_column(Text)
    provenance: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FieldSample(TimestampMixin, Base):
    __tablename__ = "field_samples"
    __table_args__ = (
        UniqueConstraint("sample_code", name="uq_field_samples_sample_code"),
        CheckConstraint("sample_medium IN ('groundwater','surface_water','estuary','river_creek','seawater_reference','other')", name="medium_allowed"),
        CheckConstraint("quality_status IN ('unreviewed','accepted','flagged','rejected')", name="quality_status_allowed"),
        CheckConstraint("sampling_depth_m IS NULL OR sampling_depth_m >= 0", name="sampling_depth_nonnegative"),
        Index("ix_field_samples_site_collected", "site_id", "collected_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    sample_code: Mapped[str] = mapped_column(String(120), nullable=False)
    site_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sampling_sites.id", ondelete="RESTRICT"), nullable=False)
    sample_medium: Mapped[str] = mapped_column(String(32), nullable=False)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sampling_depth_m: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    collection_method: Mapped[str | None] = mapped_column(String(240))
    campaign: Mapped[str | None] = mapped_column(String(240))
    field_observations: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)
    notes: Mapped[str | None] = mapped_column(Text)
    collected_by_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    field_instrument: Mapped[str | None] = mapped_column(String(240))
    preservation_method: Mapped[str | None] = mapped_column(String(240))
    laboratory_name: Mapped[str | None] = mapped_column(String(240))
    chain_of_custody: Mapped[str | None] = mapped_column(String(240))
    quality_status: Mapped[str] = mapped_column(String(20), nullable=False, default="unreviewed", server_default="unreviewed")
    quality_reviewed_by_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    quality_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    quality_notes: Mapped[str | None] = mapped_column(Text)
    source_reference: Mapped[str | None] = mapped_column(String(500))
    source_metadata: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LaboratoryResult(TimestampMixin, Base):
    __tablename__ = "laboratory_results"
    __table_args__ = (
        CheckConstraint("detection_limit IS NULL OR detection_limit >= 0", name="detection_limit_nonnegative"),
        CheckConstraint("analytical_uncertainty IS NULL OR analytical_uncertainty >= 0", name="uncertainty_nonnegative"),
        Index("ix_laboratory_results_sample_parameter", "sample_id", "parameter_code"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    sample_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("field_samples.id", ondelete="RESTRICT"), nullable=False)
    parameter_code: Mapped[str] = mapped_column(String(80), nullable=False)
    parameter_name: Mapped[str] = mapped_column(String(160), nullable=False)
    value: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    reported_value: Mapped[str | None] = mapped_column(String(120))
    unit: Mapped[str] = mapped_column(String(80), nullable=False)
    detection_limit: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    qualifier: Mapped[str | None] = mapped_column(String(32))
    analytical_uncertainty: Mapped[Decimal | None] = mapped_column(Numeric(20, 8))
    method: Mapped[str | None] = mapped_column(String(240))
    laboratory: Mapped[str | None] = mapped_column(String(240))
    instrument: Mapped[str | None] = mapped_column(String(240))
    measured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_unit: Mapped[str | None] = mapped_column(String(80))
    source_value: Mapped[str | None] = mapped_column(String(120))
    quality_flags: Mapped[list] = mapped_column(JsonDocument, nullable=False, default=list)
    source_metadata: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)


class GroundwaterLevel(TimestampMixin, Base):
    __tablename__ = "groundwater_level_observations"
    __table_args__ = (
        CheckConstraint("depth_to_water_m IS NULL OR depth_to_water_m >= 0", name="depth_to_water_nonnegative"),
        CheckConstraint("quality_status IN ('unreviewed','accepted','flagged','rejected')", name="quality_status_allowed"),
        Index("ix_groundwater_levels_site_measured", "site_id", "measured_at"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    site_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sampling_sites.id", ondelete="RESTRICT"), nullable=False)
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    depth_to_water_m: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    measuring_point: Mapped[str | None] = mapped_column(String(240))
    measuring_point_elevation_m: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    vertical_datum: Mapped[str | None] = mapped_column(String(160))
    water_level_elevation_m: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    measurement_method: Mapped[str | None] = mapped_column(String(240))
    source_reference: Mapped[str | None] = mapped_column(String(500))
    measured_by_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    quality_status: Mapped[str] = mapped_column(String(20), nullable=False, default="unreviewed", server_default="unreviewed")
    quality_reviewed_by_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    quality_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    quality_notes: Mapped[str | None] = mapped_column(Text)


class SensorCalibration(TimestampMixin, Base):
    __tablename__ = "sensor_calibrations"
    __table_args__ = (
        UniqueConstraint("device_id", "version", name="uq_sensor_calibration_device_version"),
        CheckConstraint("status IN ('draft','proposed','approved','rejected','expired')", name="status_allowed"),
        CheckConstraint("valid_from IS NULL OR valid_until IS NULL OR valid_from < valid_until", name="validity_interval"),
        Index("ix_sensor_calibrations_device_status", "device_id", "status"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    device_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("iot_devices.id", ondelete="RESTRICT"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    sensor_model: Mapped[str | None] = mapped_column(String(200))
    manufacturer: Mapped[str | None] = mapped_column(String(200))
    calibrated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    method: Mapped[str] = mapped_column(Text, nullable=False)
    reference_instrument: Mapped[str] = mapped_column(String(240), nullable=False)
    reference_standard: Mapped[str | None] = mapped_column(String(500))
    equation: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    diagnostics: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    operating_range: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", server_default="draft")
    created_by_user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    reviewed_by_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_notes: Mapped[str | None] = mapped_column(Text)


class CalibrationPoint(Base):
    __tablename__ = "sensor_calibration_points"
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    calibration_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sensor_calibrations.id", ondelete="CASCADE"), nullable=False)
    raw_voltage_mv: Mapped[Decimal] = mapped_column(Numeric(10, 3), nullable=False)
    reference_conductivity_us_cm: Mapped[Decimal] = mapped_column(Numeric(14, 4), nullable=False)
    reference_temperature_c: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    details: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)


class AssessmentMethodProfile(TimestampMixin, Base):
    __tablename__ = "assessment_method_profiles"
    __table_args__ = (UniqueConstraint("method_id", "version", name="uq_assessment_method_version"),)
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    method_id: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    scientific_reference: Mapped[str] = mapped_column(Text, nullable=False)
    factor_definitions: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    weights: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    rating_classes: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)
    configuration: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)
    approval_status: Mapped[str] = mapped_column(String(24), nullable=False, default="unapproved", server_default="unapproved")
    approved_by_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_scope: Mapped[str | None] = mapped_column(String(240))


class AssessmentRun(TimestampMixin, Base):
    __tablename__ = "assessment_runs"
    __table_args__ = (Index("ix_assessment_runs_status_created", "status", "created_at"),)
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    submitted_by_user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    method_profile_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("assessment_method_profiles.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="not_assessable", server_default="not_assessable")
    stage: Mapped[str] = mapped_column(String(80), nullable=False, default="readiness")
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    aoi_snapshot: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    selected_inputs: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    readiness_report: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    parameters: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    results: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)
    provenance: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)
    validation_status: Mapped[str] = mapped_column(String(40), nullable=False, default="not_independently_validated")
    error_detail: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)


class SamplingPlan(TimestampMixin, Base):
    __tablename__ = "sampling_plans"
    __table_args__ = (Index("ix_sampling_plans_owner_created", "created_by_user_id", "created_at"),)
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    created_by_user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    parent_plan_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("sampling_plans.id", ondelete="SET NULL"))
    aoi_snapshot: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    method: Mapped[str] = mapped_column(String(80), nullable=False)
    parameters: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    evidence_snapshot: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft", server_default="draft")


class SamplingCandidate(TimestampMixin, Base):
    __tablename__ = "sampling_candidates"
    __table_args__ = (
        CheckConstraint("status IN ('proposed','awaiting_field_verification','field_accessible','existing_accessible_site_confirmed','approved','rejected','sample_collected')", name="status_allowed"),
        Index("ix_sampling_candidates_geometry_gist", "geometry", postgresql_using="gist"),
        Index("ix_sampling_candidates_plan_status", "plan_id", "status"),
    )
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    plan_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("sampling_plans.id", ondelete="CASCADE"), nullable=False)
    geometry: Mapped[WKBElement] = mapped_column(Geometry("POINT", srid=4326, spatial_index=False), nullable=False)
    candidate_type: Mapped[str] = mapped_column(String(32), nullable=False, default="groundwater_survey_candidate")
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    nearest_verified_site_distance_m: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    nearby_site_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    criteria: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    evidence_sources: Mapped[list] = mapped_column(JsonDocument, nullable=False, default=list)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[list] = mapped_column(JsonDocument, nullable=False, default=list)
    required_field_actions: Mapped[list] = mapped_column(JsonDocument, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(48), nullable=False, default="awaiting_field_verification", server_default="awaiting_field_verification")
    review_note: Mapped[str | None] = mapped_column(Text)


class EnvironmentalImport(TimestampMixin, Base):
    __tablename__ = "environmental_imports"
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    submitted_by_user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    source_name: Mapped[str] = mapped_column(String(240), nullable=False)
    source_reference: Mapped[str | None] = mapped_column(String(1000))
    file_checksum: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    accepted_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    report: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)


class AssessmentNarrative(TimestampMixin, Base):
    __tablename__ = "assessment_narratives"
    __table_args__ = (Index("ix_assessment_narratives_run_created", "assessment_run_id", "created_at"),)
    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    assessment_run_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("assessment_runs.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str | None] = mapped_column(String(120))
    prompt_version: Mapped[str] = mapped_column(String(40), nullable=False)
    evidence_snapshot: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    narrative: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
