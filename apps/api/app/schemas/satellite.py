from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.config import settings


class SatelliteSearchIn(BaseModel):
    collection_ids: list[str] = Field(min_length=1, max_length=5)
    area_source: Literal["active_study_area", "viewport", "temporary_geojson"]
    study_area_id: UUID | None = None
    bbox: list[float] | None = Field(default=None, min_length=4, max_length=4)
    geometry: dict[str, Any] | None = None
    start: datetime
    end: datetime
    limit: int = Field(default=20, ge=1)
    filters: dict[str, Any] = Field(default_factory=dict)

    @field_validator("start", "end")
    @classmethod
    def timezone_required(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Search times must include a timezone")
        return value

    @field_validator("collection_ids")
    @classmethod
    def unique_collections(cls, values: list[str]) -> list[str]:
        if len(set(values)) != len(values):
            raise ValueError("Collection IDs must be unique")
        return values

    @field_validator("filters")
    @classmethod
    def allow_known_filter_names(cls, values: dict[str, Any]) -> dict[str, Any]:
        allowed = {"cloud_cover_max", "instrument_mode", "orbit_direction", "product_type", "polarization", "platform"}
        unknown = set(values) - allowed
        if unknown:
            raise ValueError(f"Unsupported filter fields: {', '.join(sorted(unknown))}")
        for key, value in values.items():
            if key == "cloud_cover_max":
                if not isinstance(value, (float, int)) or isinstance(value, bool) or not 0 <= value <= 100:
                    raise ValueError("cloud_cover_max must be between 0 and 100")
            elif not isinstance(value, str) or not value or len(value) > 120:
                raise ValueError(f"{key} must be a non-empty string of at most 120 characters")
            elif key == "polarization":
                parts = [part.strip().upper() for part in value.split(",")]
                if not parts or len(parts) > 4 or any(part not in {"VV", "VH", "HH", "HV"} for part in parts) or len(set(parts)) != len(parts):
                    raise ValueError("polarization must be a comma-separated set of VV, VH, HH, or HV")
                values[key] = ",".join(parts)
        return values

    @field_validator("bbox")
    @classmethod
    def bbox_wgs84(cls, values: list[float] | None) -> list[float] | None:
        if values is None:
            return values
        west, south, east, north = values
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
            raise ValueError("Bounding box must be [west,south,east,north] in WGS 84")
        return values

    @model_validator(mode="after")
    def bounds(self):
        if self.start >= self.end:
            raise ValueError("Search start must precede search end")
        if (self.end - self.start).days > 366:
            raise ValueError("Search date range cannot exceed 366 days")
        if self.limit > settings.copernicus_search_max_results:
            raise ValueError("Requested result limit exceeds the configured maximum")
        if self.area_source == "active_study_area" and (self.geometry is not None or self.bbox is not None):
            raise ValueError("Active study-area searches do not accept an uploaded geometry or viewport")
        if self.area_source == "viewport" and (self.bbox is None or self.geometry is not None):
            raise ValueError("Viewport searches require a bounding box only")
        if self.area_source == "temporary_geojson" and (self.geometry is None or self.bbox is not None):
            raise ValueError("Temporary geometry searches require GeoJSON only")
        if self.study_area_id is not None and self.area_source != "active_study_area":
            raise ValueError("study_area_id is only valid for active_study_area searches")
        return self


class SatelliteProduct(BaseModel):
    id: UUID
    provider: str
    external_item_id: str
    collection_id: str
    title: str | None
    acquired_at: datetime | None
    geometry: dict[str, Any] | None
    geometry_status: Literal["valid", "missing", "invalid"] = "missing"
    bbox: list[float] | None
    platform: str | None
    product_type: str | None
    cloud_cover: float | None
    item_url: str | None
    normalized_metadata: dict[str, Any]
    source_metadata: dict[str, Any]
    first_discovered_at: datetime
    last_refreshed_at: datetime


class SatelliteSearchOut(BaseModel):
    search_id: UUID
    products: list[SatelliteProduct]
    result_count: int
    discovered_count: int
    geometry_count: int
    downloaded_count: int
    page: int = 1
    next_page_available: bool
    provider_version: str | None
    searched_at: datetime
    search_area_source: str
    search_area_status: str | None = None
    search_area_geometry: dict[str, Any]
