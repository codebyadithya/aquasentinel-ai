"""Add durable processing jobs and geospatial raster asset catalogue.

Revision ID: 20261124_0006
Revises: 20261124_0005
"""
from alembic import op
import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261124_0006"
down_revision = "20261124_0005"
branch_labels = None
depends_on = None
json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "processing_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("submitted_by_user_id", sa.Uuid(), nullable=False),
        sa.Column("catalogue_product_id", sa.Uuid(), nullable=True),
        sa.Column("catalogue_search_id", sa.Uuid(), nullable=True),
        sa.Column("environmental_source", sa.String(80)),
        sa.Column("source_period", sa.String(32)),
        sa.Column("download_storage_key", sa.String(512)),
        sa.Column("processing_type", sa.String(40), nullable=False),
        sa.Column("requested_outputs", json_type, nullable=False),
        sa.Column("parameters", json_type, nullable=False),
        sa.Column("aoi_snapshot", json_type, nullable=False),
        sa.Column("status", sa.String(32), server_default="queued", nullable=False),
        sa.Column("progress_percent", sa.Integer(), server_default="0", nullable=False),
        sa.Column("current_stage", sa.String(80), server_default="queued", nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("retry_limit", sa.Integer(), server_default="3", nullable=False),
        sa.Column("idempotency_key", sa.String(64), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("last_heartbeat_at", sa.DateTime(timezone=True)),
        sa.Column("available_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("lease_owner", sa.String(120)),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True)),
        sa.Column("error_category", sa.String(80)),
        sa.Column("error_detail", sa.Text()),
        sa.Column("warnings", json_type, nullable=False),
        sa.Column("report", json_type, nullable=False),
        sa.Column("cancellation_requested_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('queued','downloading','validating','preprocessing','calculating','publishing','succeeded','failed','cancelled','blocked_dependency')", name="ck_processing_jobs_status_allowed"),
        sa.CheckConstraint("progress_percent BETWEEN 0 AND 100", name="ck_processing_jobs_progress_range"),
        sa.CheckConstraint("attempt_count >= 0 AND retry_limit >= 0", name="ck_processing_jobs_attempts_nonnegative"),
        sa.CheckConstraint("(catalogue_product_id IS NOT NULL AND catalogue_search_id IS NOT NULL) OR environmental_source IS NOT NULL", name="ck_processing_jobs_has_source"),
        sa.ForeignKeyConstraint(["submitted_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["catalogue_product_id"], ["satellite_catalog_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["catalogue_search_id"], ["satellite_catalog_searches.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key", name="uq_processing_jobs_idempotency_key"),
    )
    op.create_index("ix_processing_jobs_claim", "processing_jobs", ["status", "available_at", "created_at"])
    op.create_index("ix_processing_jobs_user_created", "processing_jobs", ["submitted_by_user_id", "created_at"])

    op.create_table(
        "raster_assets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("processing_job_id", sa.Uuid(), nullable=False),
        sa.Column("source_catalogue_product_id", sa.Uuid(), nullable=False),
        sa.Column("dataset_type", sa.String(64), nullable=False),
        sa.Column("indicator_id", sa.String(64), nullable=False),
        sa.Column("asset_role", sa.String(48), nullable=False),
        sa.Column("file_format", sa.String(24), server_default="COG", nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("checksum_sha256", sa.String(64), nullable=False),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("crs_epsg", sa.Integer()),
        sa.Column("resolution_x", sa.Float()),
        sa.Column("resolution_y", sa.Float()),
        sa.Column("bbox", json_type),
        sa.Column("footprint", geoalchemy2.types.Geometry(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=False)),
        sa.Column("nodata_value", sa.Float()),
        sa.Column("band_metadata", json_type, nullable=False),
        sa.Column("statistics", json_type, nullable=False),
        sa.Column("quality_metadata", json_type, nullable=False),
        sa.Column("processing_software", json_type, nullable=False),
        sa.Column("processing_parameters", json_type, nullable=False),
        sa.Column("provenance", json_type, nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["processing_job_id"], ["processing_jobs.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["source_catalogue_product_id"], ["satellite_catalog_items.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key", name="uq_raster_assets_storage_key"),
        sa.CheckConstraint("file_size_bytes > 0", name="ck_raster_assets_size_positive"),
    )
    op.create_index("ix_raster_assets_product_type", "raster_assets", ["source_catalogue_product_id", "dataset_type", "indicator_id"])
    op.create_index("ix_raster_assets_footprint_gist", "raster_assets", ["footprint"], postgresql_using="gist")

    op.create_table(
        "environmental_datasets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("dataset_type", sa.String(64), nullable=False),
        sa.Column("name", sa.String(240), nullable=False),
        sa.Column("source_name", sa.String(240), nullable=False),
        sa.Column("source_url", sa.String(2000)),
        sa.Column("source_version", sa.String(120)),
        sa.Column("licence", sa.String(500), nullable=False),
        sa.Column("source_accessed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("acquisition_period", sa.String(120)),
        sa.Column("native_resolution", sa.String(80)),
        sa.Column("crs", sa.String(80), nullable=False),
        sa.Column("units", sa.String(80)),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("checksum_sha256", sa.String(64), nullable=False),
        sa.Column("metadata", json_type, nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key", name="uq_environmental_datasets_storage_key"),
    )
    op.create_index("ix_environmental_datasets_kind_created", "environmental_datasets", ["dataset_type", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_environmental_datasets_kind_created", table_name="environmental_datasets")
    op.drop_table("environmental_datasets")
    op.drop_index("ix_raster_assets_footprint_gist", table_name="raster_assets")
    op.drop_index("ix_raster_assets_product_type", table_name="raster_assets")
    op.drop_table("raster_assets")
    op.drop_index("ix_processing_jobs_user_created", table_name="processing_jobs")
    op.drop_index("ix_processing_jobs_claim", table_name="processing_jobs")
    op.drop_table("processing_jobs")
