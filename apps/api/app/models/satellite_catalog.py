from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from geoalchemy2 import Geometry
from geoalchemy2.elements import WKBElement
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, TimestampMixin

JsonDocument = JSON().with_variant(JSONB, "postgresql")


class SatelliteCatalogItem(TimestampMixin, Base):
    __tablename__ = "satellite_catalog_items"
    __table_args__ = (
        CheckConstraint("cloud_cover IS NULL OR (cloud_cover >= 0 AND cloud_cover <= 100)", name="cloud_cover_range"),
        UniqueConstraint("provider", "collection_id", "external_item_id", name="uq_satellite_product_provider_collection_item"),
        Index("ix_satellite_catalog_items_acquired", "acquired_at"),
        Index("ix_satellite_catalog_items_collection_acquired", "collection_id", "acquired_at"),
        Index("ix_satellite_catalog_items_footprint_gist", "footprint", postgresql_using="gist"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    provider: Mapped[str] = mapped_column(String(40), nullable=False, default="cdse-stac")
    external_item_id: Mapped[str] = mapped_column(String(500), nullable=False)
    collection_id: Mapped[str] = mapped_column(String(120), nullable=False)
    title: Mapped[str | None] = mapped_column(String(500))
    acquired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    footprint: Mapped[WKBElement | None] = mapped_column(
        Geometry(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=False)
    )
    bbox: Mapped[list[float] | None] = mapped_column(JsonDocument)
    platform: Mapped[str | None] = mapped_column(String(120))
    product_type: Mapped[str | None] = mapped_column(String(120))
    cloud_cover: Mapped[float | None] = mapped_column()
    normalized_metadata: Mapped[dict[str, Any]] = mapped_column(JsonDocument, nullable=False)
    source_metadata: Mapped[dict[str, Any]] = mapped_column(JsonDocument, nullable=False)
    item_url: Mapped[str | None] = mapped_column(String(2000))
    first_discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    last_refreshed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class SatelliteCatalogSearch(TimestampMixin, Base):
    __tablename__ = "satellite_catalog_searches"
    __table_args__ = (
        CheckConstraint("search_status IN ('running', 'succeeded', 'failed')", name="search_status_allowed"),
        CheckConstraint("search_area_source IN ('active_study_area', 'viewport', 'temporary_geojson')", name="search_area_source_allowed"),
        CheckConstraint("result_count >= 0 AND current_page >= 1", name="result_page_valid"),
        Index("ix_satellite_searches_user_created", "user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    collection_ids: Mapped[list[str]] = mapped_column(JsonDocument, nullable=False)
    search_area_source: Mapped[str] = mapped_column(String(32), nullable=False)
    search_area_snapshot: Mapped[dict[str, Any]] = mapped_column(JsonDocument, nullable=False)
    datetime_interval: Mapped[str] = mapped_column(String(100), nullable=False)
    filters: Mapped[dict[str, Any]] = mapped_column(JsonDocument, nullable=False)
    result_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    current_page: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    search_status: Mapped[str] = mapped_column(String(24), nullable=False)
    provider_version: Mapped[str | None] = mapped_column(String(40))
    error_code: Mapped[str | None] = mapped_column(String(50))
    pagination_links: Mapped[list[dict[str, Any]]] = mapped_column(JsonDocument, nullable=False, default=list)


class SatelliteCatalogSearchResult(Base):
    __tablename__ = "satellite_catalog_search_results"
    __table_args__ = (
        ForeignKeyConstraint(["search_id"], ["satellite_catalog_searches.id"], ondelete="CASCADE"),
        ForeignKeyConstraint(["product_id"], ["satellite_catalog_items.id"], ondelete="CASCADE"),
        Index("ix_satellite_search_results_order", "search_id", "result_order"),
    )

    search_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    product_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    result_order: Mapped[int] = mapped_column(Integer, nullable=False)
