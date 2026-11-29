from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl, field_validator


class StudyAreaImportIn(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    slug: str = Field(min_length=3, max_length=120, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str | None = Field(default=None, max_length=4000)
    source_name: str = Field(min_length=3, max_length=300)
    source_publisher: str = Field(min_length=2, max_length=300)
    source_url: HttpUrl | None = None
    source_accessed_at: datetime | None = None
    licence: str = Field(min_length=3, max_length=2000)
    processing_method: str = Field(min_length=3, max_length=2000)
    verification_status: Literal["draft", "provisional"] = "draft"
    geojson: dict[str, Any]

    @field_validator("source_accessed_at")
    @classmethod
    def source_date_must_be_timezone_aware(cls, value: datetime | None) -> datetime | None:
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("source_accessed_at must include a timezone")
        return value


class StudyAreaVerificationIn(BaseModel):
    verification_method: str = Field(min_length=5, max_length=2000)
    notes: str | None = Field(default=None, max_length=4000)


class StudyAreaOut(BaseModel):
    id: UUID
    name: str
    slug: str
    description: str | None
    geometry: dict[str, Any]
    boundary_type: str
    source_name: str
    source_publisher: str
    source_url: str | None
    source_accessed_at: datetime | None
    licence: str
    processing_method: str
    verification_status: str
    verification_method: str | None
    verification_notes: str | None
    is_active: bool
    verified_at: datetime | None
    created_at: datetime
    updated_at: datetime


class StationDeviceFeature(BaseModel):
    device_id: str
    status: str
    firmware_version: str | None
    last_seen_at: datetime | None
