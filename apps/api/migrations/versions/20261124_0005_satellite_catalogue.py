"""Add Copernicus satellite catalogue and search history.

Revision ID: 20261124_0005
Revises: 20261123_0004
"""

from alembic import op
import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261124_0005"
down_revision = "20261123_0004"
branch_labels = None
depends_on = None

json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "satellite_catalog_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("external_item_id", sa.String(500), nullable=False),
        sa.Column("collection_id", sa.String(120), nullable=False),
        sa.Column("title", sa.String(500)),
        sa.Column("acquired_at", sa.DateTime(timezone=True)),
        sa.Column("footprint", geoalchemy2.types.Geometry(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=False)),
        sa.Column("bbox", json_type),
        sa.Column("platform", sa.String(120)),
        sa.Column("product_type", sa.String(120)),
        sa.Column("cloud_cover", sa.Float()),
        sa.Column("normalized_metadata", json_type, nullable=False),
        sa.Column("source_metadata", json_type, nullable=False),
        sa.Column("item_url", sa.String(2000)),
        sa.Column("first_discovered_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("last_refreshed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_satellite_catalog_items"),
        sa.UniqueConstraint("provider", "collection_id", "external_item_id", name="uq_satellite_product_provider_collection_item"),
        sa.CheckConstraint("cloud_cover IS NULL OR (cloud_cover >= 0 AND cloud_cover <= 100)", name="ck_satellite_catalog_items_cloud_cover_range"),
    )
    op.create_index("ix_satellite_catalog_items_acquired", "satellite_catalog_items", ["acquired_at"])
    op.create_index("ix_satellite_catalog_items_collection_acquired", "satellite_catalog_items", ["collection_id", "acquired_at"])
    op.create_index("ix_satellite_catalog_items_footprint_gist", "satellite_catalog_items", ["footprint"], postgresql_using="gist")

    op.create_table(
        "satellite_catalog_searches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("collection_ids", json_type, nullable=False),
        sa.Column("search_area_source", sa.String(32), nullable=False),
        sa.Column("search_area_snapshot", json_type, nullable=False),
        sa.Column("datetime_interval", sa.String(100), nullable=False),
        sa.Column("filters", json_type, nullable=False),
        sa.Column("result_count", sa.Integer(), nullable=False),
        sa.Column("current_page", sa.Integer(), nullable=False),
        sa.Column("search_status", sa.String(24), nullable=False),
        sa.Column("provider_version", sa.String(40)),
        sa.Column("error_code", sa.String(50)),
        sa.Column("pagination_links", json_type, nullable=False),
        sa.CheckConstraint("search_status IN ('running', 'succeeded', 'failed')", name="ck_satellite_catalog_searches_search_status_allowed"),
        sa.CheckConstraint("search_area_source IN ('active_study_area', 'viewport', 'temporary_geojson')", name="ck_satellite_catalog_searches_search_area_source_allowed"),
        sa.CheckConstraint("result_count >= 0 AND current_page >= 1", name="ck_satellite_catalog_searches_result_page_valid"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT", name="fk_satellite_catalog_searches_user_id_users"),
        sa.PrimaryKeyConstraint("id", name="pk_satellite_catalog_searches"),
    )
    op.create_index("ix_satellite_searches_user_created", "satellite_catalog_searches", ["user_id", "created_at"])

    op.create_table(
        "satellite_catalog_search_results",
        sa.Column("search_id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("result_order", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["search_id"], ["satellite_catalog_searches.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["product_id"], ["satellite_catalog_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("search_id", "product_id", name="pk_satellite_catalog_search_results"),
    )
    op.create_index("ix_satellite_search_results_order", "satellite_catalog_search_results", ["search_id", "result_order"])


def downgrade() -> None:
    op.drop_index("ix_satellite_search_results_order", table_name="satellite_catalog_search_results")
    op.drop_table("satellite_catalog_search_results")
    op.drop_index("ix_satellite_searches_user_created", table_name="satellite_catalog_searches")
    op.drop_table("satellite_catalog_searches")
    op.drop_index("ix_satellite_catalog_items_footprint_gist", table_name="satellite_catalog_items")
    op.drop_index("ix_satellite_catalog_items_collection_acquired", table_name="satellite_catalog_items")
    op.drop_index("ix_satellite_catalog_items_acquired", table_name="satellite_catalog_items")
    op.drop_table("satellite_catalog_items")
