from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.monitoring_station import MonitoringStation
    from app.models.sensor_reading import SensorReading


class IoTDevice(TimestampMixin, Base):
    __tablename__ = "iot_devices"
    __table_args__ = (
        CheckConstraint(
            "status IN ('unknown', 'active', 'inactive', 'disabled', 'decommissioned')", name="status"
        ),
        CheckConstraint(
            "sample_source IN ('demo_sample', 'field_sample', 'laboratory_sample', 'simulated')",
            name="sample_source_allowed",
        ),
        Index("ix_iot_devices_station_id", "station_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    external_device_id: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    device_name: Mapped[str | None] = mapped_column(String(200))
    hardware_model: Mapped[str | None] = mapped_column(String(128))
    firmware_version: Mapped[str | None] = mapped_column(String(64))
    sample_source: Mapped[str] = mapped_column(String(32), nullable=False, default="demo_sample", server_default="demo_sample")
    auth_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    token_issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    token_revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="unknown", server_default="unknown")
    station_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("monitoring_stations.id", ondelete="SET NULL"), nullable=True
    )
    first_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_ip: Mapped[str | None] = mapped_column(String(45))
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    station: Mapped["MonitoringStation | None"] = relationship(back_populates="devices")
    readings: Mapped[list["SensorReading"]] = relationship(back_populates="device")
