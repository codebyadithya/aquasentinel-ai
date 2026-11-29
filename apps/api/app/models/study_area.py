from datetime import datetime
from uuid import UUID, uuid4

from geoalchemy2 import Geometry
from geoalchemy2.elements import WKBElement
from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin


class StudyArea(TimestampMixin, Base):
    __tablename__ = "study_areas"
    __table_args__ = (
        CheckConstraint(
            "boundary_type = 'operational_study_area'", name="boundary_type_allowed"
        ),
        CheckConstraint(
            "verification_status IN ('draft', 'provisional', 'verified')",
            name="verification_status_allowed",
        ),
        CheckConstraint(
            "verification_status <> 'verified' OR (verified_by IS NOT NULL AND verified_at IS NOT NULL AND verification_method IS NOT NULL)",
            name="verified_boundary_requires_record",
        ),
        Index("ix_study_areas_geometry_gist", "geometry", postgresql_using="gist"),
        Index("ix_study_areas_active", "is_active"),
        Index(
            "uq_study_areas_one_active",
            "is_active",
            unique=True,
            postgresql_where=text("is_active IS TRUE"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    geometry: Mapped[WKBElement] = mapped_column(
        Geometry(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=False), nullable=False
    )
    boundary_type: Mapped[str] = mapped_column(
        String(48), nullable=False, default="operational_study_area", server_default="operational_study_area"
    )
    source_name: Mapped[str] = mapped_column(String(300), nullable=False)
    source_publisher: Mapped[str] = mapped_column(String(300), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1000))
    source_accessed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    licence: Mapped[str] = mapped_column(Text, nullable=False)
    processing_method: Mapped[str] = mapped_column(Text, nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="draft", server_default="draft"
    )
    verification_method: Mapped[str | None] = mapped_column(Text)
    verification_notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=False, server_default="false")
    verified_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
