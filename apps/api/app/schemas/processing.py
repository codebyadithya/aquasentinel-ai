from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProcessingJobCreate(BaseModel):
    product_id: UUID
    search_id: UUID
    requested_outputs: list[str] = Field(min_length=1, max_length=8)
    parameters: dict[str, Any] = Field(default_factory=dict)

    @field_validator("requested_outputs")
    @classmethod
    def validate_outputs(cls, values: list[str]) -> list[str]:
        allowed = {"ndwi", "mndwi", "ndvi", "vv_backscatter", "vh_backscatter"}
        if len(set(values)) != len(values) or set(values) - allowed:
            raise ValueError("Requested outputs contain duplicates or unsupported indicators")
        return values

    @field_validator("parameters")
    @classmethod
    def bounded_parameters(cls, value: dict[str, Any]) -> dict[str, Any]:
        if len(str(value).encode("utf-8")) > 8_192:
            raise ValueError("Processing parameters exceed the size limit")
        unknown = set(value) - {"water_candidate_threshold", "speckle_filter", "composite"}
        if unknown:
            raise ValueError(f"Unsupported processing parameters: {', '.join(sorted(unknown))}")
        threshold = value.get("water_candidate_threshold")
        if threshold is not None and (isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not -1 <= threshold <= 1):
            raise ValueError("Optional candidate threshold must be between -1 and 1")
        if "speckle_filter" in value and not isinstance(value["speckle_filter"], bool):
            raise ValueError("speckle_filter must be a boolean")
        return value


class ChirpsMonthlyImportIn(BaseModel):
    year: int = Field(ge=1981, le=2100)
    month: int = Field(ge=1, le=12)


class ProcessingJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    catalogue_product_id: UUID | None
    catalogue_search_id: UUID | None
    processing_type: str
    requested_outputs: list[str]
    parameters: dict[str, Any]
    status: str
    progress_percent: int
    current_stage: str
    attempt_count: int
    retry_limit: int
    warnings: list[Any]
    report: dict[str, Any]
    error_category: str | None
    error_detail: str | None
    submitted_by_user_id: UUID
    aoi_snapshot: dict[str, Any]
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None
    last_heartbeat_at: datetime | None
    cancellation_requested_at: datetime | None


class RasterAssetOut(BaseModel):
    id: UUID
    processing_job_id: UUID | None = None
    dataset_type: str
    indicator_id: str
    asset_role: str
    file_format: str
    file_size_bytes: int
    crs_epsg: int | None
    resolution_x: float | None
    resolution_y: float | None
    bbox: list[float] | None
    nodata_value: float | None
    band_metadata: list[Any]
    statistics: dict[str, Any]
    quality_metadata: dict[str, Any]
    provenance: dict[str, Any]
    created_at: datetime


class IndicatorOut(BaseModel):
    indicator_id: str
    name: str
    description: str
    formula: str | None
    input_bands: list[str]
    units: str
    native_input_resolutions_m: dict[str, int] | None
    output_resolution_m: int | None
    valid_range: list[float] | None
    limitations: str


class EnvironmentalDatasetOut(BaseModel):
    id: UUID
    dataset_type: str
    name: str
    source_name: str
    source_url: str | None
    source_version: str | None
    licence: str
    source_accessed_at: datetime
    acquisition_period: str | None
    native_resolution: str | None
    crs: str
    units: str | None
    file_size_bytes: int
    checksum_sha256: str
    metadata: dict[str, Any]
    created_at: datetime


class JobStatusFilter(BaseModel):
    status: Literal["queued", "downloading", "validating", "preprocessing", "calculating", "publishing", "succeeded", "failed", "cancelled", "blocked_dependency"] | None = None
