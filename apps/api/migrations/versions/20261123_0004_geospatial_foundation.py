"""Add sourced study-area geometry and station coordinate provenance.

Revision ID: 20261123_0004
Revises: 20261123_0003
"""

from alembic import op
import geoalchemy2
import sqlalchemy as sa

revision = "20261123_0004"
down_revision = "20261123_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("monitoring_stations", sa.Column("coordinate_source", sa.String(300)))
    op.add_column("monitoring_stations", sa.Column("coordinate_source_url", sa.String(1000)))
    op.add_column("monitoring_stations", sa.Column("coordinate_verification_notes", sa.Text()))
    op.add_column("monitoring_stations", sa.Column("coordinate_verified_by", sa.Uuid()))
    op.add_column(
        "monitoring_stations", sa.Column("coordinate_verified_at", sa.DateTime(timezone=True))
    )
    # Existing "verified" labels had no stored provenance. Preserve points but
    # remove unsupported verification claims before enforcing the new checks.
    op.execute(
        "UPDATE monitoring_stations SET coordinate_verification_status = 'unverified' "
        "WHERE coordinate_verification_status = 'verified'"
    )
    op.create_foreign_key(
        "fk_monitoring_stations_coordinate_verified_by_users",
        "monitoring_stations",
        "users",
        ["coordinate_verified_by"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "ck_monitoring_stations_verified_coordinates_require_source",
        "monitoring_stations",
        "coordinate_verification_status <> 'verified' OR coordinate_source IS NOT NULL",
    )
    op.create_check_constraint(
        "ck_monitoring_stations_verified_coordinates_require_timestamp",
        "monitoring_stations",
        "coordinate_verification_status <> 'verified' OR coordinate_verified_at IS NOT NULL",
    )
    op.create_check_constraint(
        "ck_monitoring_stations_verified_coordinates_require_user",
        "monitoring_stations",
        "coordinate_verification_status <> 'verified' OR coordinate_verified_by IS NOT NULL",
    )
    op.create_table(
        "study_areas",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("geometry", geoalchemy2.types.Geometry(geometry_type="MULTIPOLYGON", srid=4326, spatial_index=False), nullable=False),
        sa.Column("boundary_type", sa.String(48), server_default="operational_study_area", nullable=False),
        sa.Column("source_name", sa.String(300), nullable=False),
        sa.Column("source_publisher", sa.String(300), nullable=False),
        sa.Column("source_url", sa.String(1000), nullable=True),
        sa.Column("source_accessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("licence", sa.Text(), nullable=False),
        sa.Column("processing_method", sa.Text(), nullable=False),
        sa.Column("verification_status", sa.String(24), server_default="draft", nullable=False),
        sa.Column("verification_method", sa.Text(), nullable=True),
        sa.Column("verification_notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("verified_by", sa.Uuid(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("boundary_type = 'operational_study_area'", name="ck_study_areas_boundary_type_allowed"),
        sa.CheckConstraint("verification_status IN ('draft', 'provisional', 'verified')", name="ck_study_areas_verification_status_allowed"),
        sa.CheckConstraint("verification_status <> 'verified' OR (verified_by IS NOT NULL AND verified_at IS NOT NULL AND verification_method IS NOT NULL)", name="ck_study_areas_verified_boundary_requires_record"),
        sa.ForeignKeyConstraint(["verified_by"], ["users.id"], ondelete="SET NULL", name="fk_study_areas_verified_by_users"),
        sa.PrimaryKeyConstraint("id", name="pk_study_areas"),
        sa.UniqueConstraint("slug", name="uq_study_areas_slug"),
    )
    op.create_index("ix_study_areas_geometry_gist", "study_areas", ["geometry"], postgresql_using="gist")
    op.create_index("ix_study_areas_active", "study_areas", ["is_active"])
    op.create_index(
        "uq_study_areas_one_active",
        "study_areas",
        ["is_active"],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )


def downgrade() -> None:
    op.drop_index("uq_study_areas_one_active", table_name="study_areas")
    op.drop_index("ix_study_areas_active", table_name="study_areas")
    op.drop_index("ix_study_areas_geometry_gist", table_name="study_areas")
    op.drop_table("study_areas")
    op.drop_constraint("ck_monitoring_stations_verified_coordinates_require_user", "monitoring_stations", type_="check")
    op.drop_constraint("ck_monitoring_stations_verified_coordinates_require_timestamp", "monitoring_stations", type_="check")
    op.drop_constraint("ck_monitoring_stations_verified_coordinates_require_source", "monitoring_stations", type_="check")
    op.drop_constraint("fk_monitoring_stations_coordinate_verified_by_users", "monitoring_stations", type_="foreignkey")
    for column in (
        "coordinate_verified_at",
        "coordinate_verified_by",
        "coordinate_verification_notes",
        "coordinate_source_url",
        "coordinate_source",
    ):
        op.drop_column("monitoring_stations", column)
