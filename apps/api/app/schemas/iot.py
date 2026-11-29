from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SampleSource = Literal["demo_sample", "field_sample", "laboratory_sample", "simulated"]


class DeviceProvisionIn(BaseModel):
    device_id: str = Field(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.:-]+$")
    device_name: str | None = Field(default=None, max_length=200)
    hardware_model: str | None = Field(default=None, max_length=128)
    firmware_version: str | None = Field(default=None, max_length=64)
    sample_source: SampleSource = "demo_sample"
    station_id: UUID | None = None


class DeviceUpdateIn(BaseModel):
    device_name: str | None = Field(default=None, max_length=200)
    hardware_model: str | None = Field(default=None, max_length=128)
    firmware_version: str | None = Field(default=None, max_length=64)
    status: Literal["active", "inactive", "disabled", "decommissioned"] | None = None
    station_id: UUID | None = None
    sample_source: SampleSource | None = None

    @model_validator(mode="after")
    def reject_null_required_updates(self):
        for field in ("status", "sample_source"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class DeviceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: UUID
    device_id: str = Field(validation_alias="external_device_id")
    device_name: str | None
    hardware_model: str | None
    firmware_version: str | None
    sample_source: SampleSource
    status: str
    station_id: UUID | None
    first_seen_at: datetime | None
    last_seen_at: datetime | None
    last_ip: str | None
    created_at: datetime
    updated_at: datetime


class ProvisionedDeviceOut(DeviceOut):
    device_token: str


class StationCreateIn(BaseModel):
    station_code: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.:-]+$")
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    station_type: str = Field(min_length=1, max_length=64)
    status: Literal["planned", "active", "inactive", "decommissioned"] = "planned"
    longitude: float | None = Field(default=None, ge=-180, le=180)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    coordinate_verification_status: Literal["unverified", "verified", "not_applicable"] = "unverified"

    @model_validator(mode="after")
    def paired_coordinates(self):
        if (self.longitude is None) != (self.latitude is None):
            raise ValueError("longitude and latitude must be supplied together")
        if self.coordinate_verification_status == "verified":
            raise ValueError("coordinates must be verified through the provenance workflow")
        return self


class StationUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    station_type: str | None = Field(default=None, min_length=1, max_length=64)
    status: Literal["planned", "active", "inactive", "decommissioned"] | None = None
    longitude: float | None = Field(default=None, ge=-180, le=180)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    coordinate_source: str | None = Field(default=None, max_length=300)
    coordinate_source_url: str | None = Field(default=None, max_length=1000)
    coordinate_verification_notes: str | None = None

    @model_validator(mode="after")
    def paired_coordinates(self):
        if ("longitude" in self.model_fields_set) != ("latitude" in self.model_fields_set):
            raise ValueError("longitude and latitude must be updated together")
        for field in ("name", "station_type", "status"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class CoordinateVerificationIn(BaseModel):
    source: str = Field(min_length=3, max_length=300)
    source_url: str | None = Field(default=None, max_length=1000)
    method: str = Field(min_length=3, max_length=2000)
    notes: str | None = Field(default=None, max_length=4000)


class StationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: UUID = Field(validation_alias="id")
    station_code: str
    name: str
    description: str | None
    station_type: str = Field(validation_alias="classification")
    status: str = Field(validation_alias="operational_status")
    longitude: float | None = None
    latitude: float | None = None
    coordinate_verification_status: str
    coordinate_source: str | None = None
    coordinate_source_url: str | None = None
    coordinate_verification_notes: str | None = None
    coordinate_verified_at: datetime | None = None
    device_ids: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class ReadingIn(BaseModel):
    device_id: str = Field(min_length=1, max_length=128)
    boot_id: str = Field(min_length=1, max_length=128)
    sequence: int = Field(ge=1, le=2_147_483_647)
    tds_adc_raw: int = Field(ge=0, le=4095)
    tds_probe_voltage_mv: Decimal = Field(ge=0, le=3300, max_digits=8, decimal_places=2)
    water_temp_c: Decimal | None = Field(default=None, max_digits=5, decimal_places=2)
    temperature_valid: bool
    calibration_status: str = Field(min_length=1, max_length=64)
    source: SampleSource
    sampled_at_utc: datetime | None = None
    station_id: UUID | None = None
    firmware_version: str | None = Field(default=None, max_length=64)
    hardware_model: str | None = Field(default=None, max_length=128)
    wifi_rssi_dbm: int | None = Field(default=None, ge=-127, le=0)

    @field_validator("sampled_at_utc")
    @classmethod
    def sampling_time_must_have_timezone(cls, value: datetime | None):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("sampled_at_utc must include a timezone")
        return value

    @model_validator(mode="after")
    def validate_temperature(self):
        if self.temperature_valid and (
            self.water_temp_c is None
            or not Decimal("-55") <= self.water_temp_c < Decimal("125")
        ):
            raise ValueError("valid temperature must be present and within DS18B20 range [-55, 125)")
        if self.water_temp_c is not None and not Decimal("-55") <= self.water_temp_c < Decimal("125"):
            raise ValueError("temperature is outside the DS18B20 measurement range")
        return self


class ReadingOut(BaseModel):
    id: UUID
    device_id: str
    station_id: UUID | None
    boot_id: str
    sequence: int
    sampled_at_utc: datetime | None = None
    received_at_utc: datetime
    tds_adc_raw: int
    tds_probe_voltage_mv: float
    water_temp_c: float | None
    temperature_valid: bool
    calibration_status: str
    source: SampleSource
    wifi_rssi_dbm: int | None = None


class IngestResult(BaseModel):
    accepted: bool
    duplicate: bool
    device_id: str
    sequence: int
    received_at_utc: datetime | None


class DeviceHealthOut(BaseModel):
    device_id: str
    status: str
    last_seen_at: datetime | None
    seconds_since_contact: float | None
    last_ip: str | None
    latest_sequence: int | None = None
    latest_received_at: datetime | None = None
    wifi_rssi_dbm: int | None = None
