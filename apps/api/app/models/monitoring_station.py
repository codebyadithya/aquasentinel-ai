from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from geoalchemy2 import Geometry
from geoalchemy2.elements import WKBElement
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.iot_device import IoTDevice


class MonitoringStation(TimestampMixin, Base):
    __tablename__ = "monitoring_stations"
    __table_args__ = (
        CheckConstraint(
            "coordinate_verification_status IN ('unverified', 'verified', 'not_applicable')",
            name="coordinate_verification_status",
        ),
        CheckConstraint(
            "coordinate_verification_status <> 'verified' OR location IS NOT NULL",
            name="verified_coordinates_require_location",
        ),
        CheckConstraint(
            "coordinate_verification_status <> 'verified' OR coordinate_source IS NOT NULL",
            name="verified_coordinates_require_source",
        ),
        CheckConstraint(
            "coordinate_verification_status <> 'verified' OR coordinate_verified_at IS NOT NULL",
            name="verified_coordinates_require_timestamp",
        ),
        CheckConstraint(
            "coordinate_verification_status <> 'verified' OR coordinate_verified_by IS NOT NULL",
            name="verified_coordinates_require_user",
        ),
        CheckConstraint(
            "operational_status IN ('planned', 'active', 'inactive', 'decommissioned')",
            name="operational_status",
        ),
        Index("ix_monitoring_stations_location_gist", "location", postgresql_using="gist"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    station_code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    classification: Mapped[str] = mapped_column(String(64), nullable=False)
    operational_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="planned", server_default="planned"
    )
    location: Mapped[WKBElement | None] = mapped_column(
        Geometry(geometry_type="POINT", srid=4326, spatial_index=False), nullable=True
    )
    coordinate_verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="unverified", server_default="unverified"
    )
    coordinate_source: Mapped[str | None] = mapped_column(String(300))
    coordinate_source_url: Mapped[str | None] = mapped_column(String(1000))
    coordinate_verification_notes: Mapped[str | None] = mapped_column(Text)
    coordinate_verified_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    coordinate_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    devices: Mapped[list["IoTDevice"]] = relationship(back_populates="station")
