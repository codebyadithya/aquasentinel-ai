from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:
    from app.models.iot_device import IoTDevice


class SensorReading(Base):
    __tablename__ = "sensor_readings"
    __table_args__ = (
        UniqueConstraint(
            "device_id", "boot_id", "sequence", name="uq_sensor_readings_device_boot_sequence"
        ),
        UniqueConstraint(
            "legacy_source", "legacy_record_id", name="uq_sensor_readings_legacy_record"
        ),
        CheckConstraint("sequence >= 1", name="sequence_positive"),
        CheckConstraint("tds_adc_raw >= 0 AND tds_adc_raw <= 4095", name="tds_adc_range"),
        CheckConstraint(
            "tds_probe_voltage_mv >= 0 AND tds_probe_voltage_mv <= 3300",
            name="tds_probe_voltage_range",
        ),
        CheckConstraint(
            "temperature_valid IS FALSE OR (water_temp_c IS NOT NULL "
            "AND water_temp_c >= -55 AND water_temp_c < 125)",
            name="valid_temperature_range",
        ),
        CheckConstraint(
            "sample_source IN ('demo_sample', 'field_sample', 'laboratory_sample', 'simulated')",
            name="sample_source_allowed",
        ),
        CheckConstraint("length(boot_id) > 0", name="boot_id_nonempty"),
        CheckConstraint("length(calibration_status) > 0", name="calibration_status_nonempty"),
        CheckConstraint(
            "wifi_rssi_dbm IS NULL OR (wifi_rssi_dbm >= -127 AND wifi_rssi_dbm <= 0)",
            name="wifi_rssi_range",
        ),
        Index("ix_sensor_readings_device_received_at", "device_id", "received_at"),
        Index("ix_sensor_readings_received_at", "received_at"),
        Index("ix_sensor_readings_station_received_at", "station_id", "received_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    device_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("iot_devices.id", ondelete="RESTRICT"), nullable=False
    )
    station_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("monitoring_stations.id", ondelete="SET NULL"), nullable=True
    )
    boot_id: Mapped[str] = mapped_column(String(128), nullable=False)
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    sampled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    tds_adc_raw: Mapped[int] = mapped_column(Integer, nullable=False)
    tds_probe_voltage_mv: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    water_temp_c: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    temperature_valid: Mapped[bool] = mapped_column(Boolean, nullable=False)
    calibration_status: Mapped[str] = mapped_column(String(64), nullable=False)
    sample_source: Mapped[str] = mapped_column(String(32), nullable=False)
    quality_flags: Mapped[list[str] | None] = mapped_column(JSON)
    wifi_rssi_dbm: Mapped[int | None] = mapped_column(Integer)
    legacy_source: Mapped[str | None] = mapped_column(String(1024))
    legacy_record_id: Mapped[int | None] = mapped_column(BigInteger)

    device: Mapped["IoTDevice"] = relationship(back_populates="readings")
