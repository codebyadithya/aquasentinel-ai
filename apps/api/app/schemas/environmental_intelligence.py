from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SamplingSiteCreate(BaseModel):
    site_code: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=2, max_length=240)
    site_type: Literal["groundwater_well", "observation_well", "piezometer", "surface_water", "estuary", "seawater_reference", "other"]
    longitude: float | None = Field(default=None, ge=-180, le=180)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    coordinate_source: str | None = Field(default=None, max_length=300)
    coordinate_source_url: str | None = Field(default=None, max_length=1000)
    aquifer_identifier: str | None = None
    aquifer_type: str | None = None
    total_depth_m: float | None = Field(default=None, gt=0)
    hydraulic_conductivity_m_day: float | None = Field(default=None, gt=0)
    aquifer_thickness_m: float | None = Field(default=None, gt=0)
    hydrogeology_source: str | None = Field(default=None, max_length=300)
    hydrogeology_reference: str | None = Field(default=None, max_length=1000)
    ground_elevation_m: float | None = None
    vertical_datum: str | None = None
    construction_details: str | None = None

    @field_validator("coordinate_source_url")
    @classmethod
    def require_https(cls, value):
        if value and not value.startswith("https://"):
            raise ValueError("Coordinate source URL must use HTTPS")
        return value

    @field_validator("hydrogeology_reference")
    @classmethod
    def hydro_reference_https(cls, value):
        if value and not value.startswith("https://"):
            raise ValueError("Hydrogeology source reference must use HTTPS")
        return value


class FieldSampleCreate(BaseModel):
    sample_code: str = Field(min_length=2, max_length=120)
    site_id: UUID
    sample_medium: Literal["groundwater", "surface_water", "estuary", "river_creek", "seawater_reference", "other"]
    collected_at: datetime
    sampling_depth_m: float | None = Field(default=None, ge=0)
    collection_method: str | None = None
    campaign: str | None = None
    field_observations: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = None
    field_instrument: str | None = None
    preservation_method: str | None = None
    laboratory_name: str | None = None
    chain_of_custody: str | None = None
    source_reference: str | None = None

    @field_validator("collected_at")
    @classmethod
    def timezone_required(cls, value):
        if value.tzinfo is None:
            raise ValueError("Collection timestamp must include a timezone")
        return value


class LabResultCreate(BaseModel):
    sample_id: UUID
    parameter_code: str = Field(min_length=1, max_length=80)
    parameter_name: str = Field(min_length=1, max_length=160)
    value: float | None = None
    reported_value: str | None = None
    unit: str = Field(min_length=1, max_length=80)
    detection_limit: float | None = Field(default=None, ge=0)
    qualifier: str | None = None
    method: str | None = None
    laboratory: str | None = None
    measured_at: datetime | None = None
    source_unit: str | None = None
    source_value: str | None = None

    @field_validator("measured_at")
    @classmethod
    def measurement_timezone(cls, value):
        if value is not None and value.tzinfo is None:
            raise ValueError("Measurement timestamp must include a timezone")
        return value


class SamplingPlanCreate(BaseModel):
    aoi_geojson: dict[str, Any]
    aoi_source: Literal["temporary_geojson", "configured_study_area"] = "temporary_geojson"
    source_description: str = Field(min_length=5, max_length=500)
    candidate_count: int = Field(default=10, ge=1, le=200)
    minimum_separation_m: int = Field(default=500, ge=25, le=50000)
    site_categories: list[str] = Field(default_factory=lambda: ["groundwater_well", "observation_well", "piezometer"], max_length=7)
    parent_plan_id: UUID | None = None

    @field_validator("site_categories")
    @classmethod
    def groundwater_categories_only(cls, value):
        allowed = {"groundwater_well", "observation_well", "piezometer"}
        if not value or set(value) - allowed:
            raise ValueError("Coverage ranking currently supports groundwater wells, observation wells and piezometers only")
        return sorted(set(value))


class GroundwaterLevelCreate(BaseModel):
    site_id: UUID
    measured_at: datetime
    depth_to_water_m: float | None = Field(default=None, ge=0)
    measuring_point: str | None = None
    measuring_point_elevation_m: float | None = None
    vertical_datum: str | None = None
    measurement_method: str | None = None
    source_reference: str | None = None

    @field_validator("measured_at")
    @classmethod
    def timestamp_has_timezone(cls, value):
        if value.tzinfo is None:
            raise ValueError("Measurement timestamp must include a timezone")
        return value

    @field_validator("vertical_datum")
    @classmethod
    def strip_datum(cls, value):
        return value.strip() if value else value


class CalibrationPointIn(BaseModel):
    raw_voltage_mv: float = Field(ge=0, le=3300)
    reference_conductivity_us_cm: float = Field(gt=0)
    reference_temperature_c: float | None = None
    measured_at: datetime
    details: dict[str, Any] = Field(default_factory=dict)

    @field_validator("measured_at")
    @classmethod
    def point_timestamp_has_timezone(cls, value):
        if value.tzinfo is None:
            raise ValueError("Calibration-point time must include a timezone")
        return value


class CalibrationCreate(BaseModel):
    device_id: UUID
    sensor_model: str | None = None
    manufacturer: str | None = None
    calibrated_at: datetime
    method: str = Field(min_length=10)
    reference_instrument: str = Field(min_length=3)
    reference_standard: str | None = None
    reference_temperature_method: str | None = None
    points: list[CalibrationPointIn] = Field(min_length=2, max_length=50)

    @field_validator("calibrated_at")
    @classmethod
    def calibration_datetime_timezone(cls, value):
        if value.tzinfo is None:
            raise ValueError("Calibration datetime must include a timezone")
        return value


class AssessmentRunCreate(BaseModel):
    aoi: dict[str, Any]


class SamplingSiteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    site_code: str
    name: str
    site_type: str
    coordinate_status: str
    aquifer_identifier: str | None
    aquifer_type: str | None
    total_depth_m: float | None
    ground_elevation_m: float | None
    vertical_datum: str | None
    is_active: bool
    created_at: datetime
