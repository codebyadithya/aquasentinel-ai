from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from geoalchemy2 import Geometry
from geoalchemy2.elements import WKBElement
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    BigInteger,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin

JsonDocument = JSON().with_variant(JSONB, "postgresql")
JOB_STATUSES = frozenset(
    {
        "queued",
        "downloading",
        "validating",
        "preprocessing",
        "calculating",
        "publishing",
        "succeeded",
        "failed",
        "cancelled",
        "blocked_dependency",
    }
)


class ProcessingJob(TimestampMixin, Base):
    __tablename__ = "processing_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued','downloading','validating','preprocessing','calculating','publishing','succeeded','failed','cancelled','blocked_dependency')",
            name="status_allowed",
        ),
        CheckConstraint("progress_percent BETWEEN 0 AND 100", name="progress_range"),
        CheckConstraint("attempt_count >= 0 AND retry_limit >= 0", name="attempts_nonnegative"),
        CheckConstraint("(catalogue_product_id IS NOT NULL AND catalogue_search_id IS NOT NULL) OR environmental_source IS NOT NULL", name="has_source"),
        Index("ix_processing_jobs_claim", "status", "available_at", "created_at"),
        Index("ix_processing_jobs_user_created", "submitted_by_user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    submitted_by_user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    catalogue_product_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("satellite_catalog_items.id", ondelete="RESTRICT")
    )
    catalogue_search_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("satellite_catalog_searches.id", ondelete="RESTRICT")
    )
    environmental_source: Mapped[str | None] = mapped_column(String(80))
    source_period: Mapped[str | None] = mapped_column(String(32))
    download_storage_key: Mapped[str | None] = mapped_column(String(512))
    processing_type: Mapped[str] = mapped_column(String(40), nullable=False)
    requested_outputs: Mapped[list[str]] = mapped_column(JsonDocument, nullable=False)
    parameters: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    aoi_snapshot: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued", server_default="queued")
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    current_stage: Mapped[str] = mapped_column(String(80), nullable=False, default="queued", server_default="queued")
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    retry_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=3, server_default="3")
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    lease_owner: Mapped[str | None] = mapped_column(String(120))
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_category: Mapped[str | None] = mapped_column(String(80))
    error_detail: Mapped[str | None] = mapped_column(Text)
    warnings: Mapped[list] = mapped_column(JsonDocument, nullable=False, default=list)
    report: Mapped[dict] = mapped_column(JsonDocument, nullable=False, default=dict)
    cancellation_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RasterAsset(TimestampMixin, Base):
    __tablename__ = "raster_assets"
    __table_args__ = (
        Index("ix_raster_assets_product_type", "source_catalogue_product_id", "dataset_type", "indicator_id"),
        Index("ix_raster_assets_footprint_gist", "footprint", postgresql_using="gist"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    processing_job_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("processing_jobs.id", ondelete="RESTRICT"), nullable=False
    )
    source_catalogue_product_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("satellite_catalog_items.id", ondelete="RESTRICT"), nullable=False
    )
    dataset_type: Mapped[str] = mapped_column(String(64), nullable=False)
    indicator_id: Mapped[str] = mapped_column(String(64), nullable=False)
    asset_role: Mapped[str] = mapped_column(String(48), nullable=False)
    file_format: Mapped[str] = mapped_column(String(24), nullable=False, default="COG")
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    crs_epsg: Mapped[int | None] = mapped_column(Integer)
    resolution_x: Mapped[float | None] = mapped_column(Float)
    resolution_y: Mapped[float | None] = mapped_column(Float)
    bbox: Mapped[list | None] = mapped_column(JsonDocument)
    footprint: Mapped[WKBElement | None] = mapped_column(
        Geometry(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=False)
    )
    nodata_value: Mapped[float | None] = mapped_column(Float)
    band_metadata: Mapped[list] = mapped_column(JsonDocument, nullable=False)
    statistics: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    quality_metadata: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    processing_software: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    processing_parameters: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    provenance: Mapped[dict] = mapped_column(JsonDocument, nullable=False)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True, server_default="true")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EnvironmentalDataset(TimestampMixin, Base):
    __tablename__ = "environmental_datasets"
    __table_args__ = (Index("ix_environmental_datasets_kind_created", "dataset_type", "created_at"),)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    dataset_type: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(240), nullable=False)
    source_name: Mapped[str] = mapped_column(String(240), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(2000))
    source_version: Mapped[str | None] = mapped_column(String(120))
    licence: Mapped[str] = mapped_column(String(500), nullable=False)
    source_accessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    acquisition_period: Mapped[str | None] = mapped_column(String(120))
    native_resolution: Mapped[str | None] = mapped_column(String(80))
    crs: Mapped[str] = mapped_column(String(80), nullable=False)
    units: Mapped[str | None] = mapped_column(String(80))
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_metadata: Mapped[dict] = mapped_column("metadata", JsonDocument, nullable=False)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True, server_default="true")
