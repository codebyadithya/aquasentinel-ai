"""Create core station, device, and sensor-reading tables.

Revision ID: 20261123_0001
Revises:
Create Date: 2026-11-23
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from geoalchemy2 import Geometry

revision: str = "20261123_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "monitoring_stations",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("station_code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("classification", sa.String(length=64), nullable=False),
        sa.Column("operational_status", sa.String(length=32), server_default="planned", nullable=False),
        sa.Column("location", Geometry(geometry_type="POINT", srid=4326, spatial_index=False), nullable=True),
        sa.Column("coordinate_verification_status", sa.String(length=24), server_default="unverified", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "coordinate_verification_status IN ('unverified', 'verified', 'not_applicable')",
            name="ck_monitoring_stations_coordinate_verification_status",
        ),
        sa.CheckConstraint(
            "coordinate_verification_status <> 'verified' OR location IS NOT NULL",
            name="ck_monitoring_stations_verified_coordinates_require_location",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_monitoring_stations"),
        sa.UniqueConstraint("station_code", name="uq_monitoring_stations_station_code"),
    )
    op.create_index(
        "ix_monitoring_stations_location_gist",
        "monitoring_stations",
        ["location"],
        unique=False,
        postgresql_using="gist",
    )

    op.create_table(
        "iot_devices",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("external_device_id", sa.String(length=128), nullable=False),
        sa.Column("hardware_model", sa.String(length=128), nullable=True),
        sa.Column("firmware_version", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=24), server_default="unknown", nullable=False),
        sa.Column("station_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('unknown', 'active', 'inactive', 'decommissioned')",
            name="ck_iot_devices_status",
        ),
        sa.ForeignKeyConstraint(
            ["station_id"], ["monitoring_stations.id"], name="fk_iot_devices_station_id_monitoring_stations", ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_iot_devices"),
        sa.UniqueConstraint("external_device_id", name="uq_iot_devices_external_device_id"),
    )
    op.create_index("ix_iot_devices_station_id", "iot_devices", ["station_id"])

    op.create_table(
        "sensor_readings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("device_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("boot_id", sa.String(length=128), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("sampled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("tds_adc_raw", sa.Integer(), nullable=False),
        sa.Column("tds_probe_voltage_mv", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("water_temp_c", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("temperature_valid", sa.Boolean(), nullable=False),
        sa.Column("calibration_status", sa.String(length=64), nullable=False),
        sa.Column("sample_source", sa.String(length=32), nullable=False),
        sa.Column("quality_flags", sa.JSON(), nullable=True),
        sa.Column("legacy_source", sa.String(length=1024), nullable=True),
        sa.Column("legacy_record_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("sequence >= 1", name="ck_sensor_readings_sequence_positive"),
        sa.CheckConstraint(
            "tds_adc_raw >= 0 AND tds_adc_raw <= 4095", name="ck_sensor_readings_tds_adc_range"
        ),
        sa.CheckConstraint(
            "tds_probe_voltage_mv >= 0 AND tds_probe_voltage_mv <= 3300",
            name="ck_sensor_readings_tds_probe_voltage_range",
        ),
        sa.CheckConstraint(
            "temperature_valid IS FALSE OR (water_temp_c IS NOT NULL AND water_temp_c >= -55 AND water_temp_c < 125)",
            name="ck_sensor_readings_valid_temperature_range",
        ),
        sa.CheckConstraint(
            "sample_source IN ('demo_sample', 'field_sample', 'laboratory_sample', 'simulated')",
            name="ck_sensor_readings_sample_source_allowed",
        ),
        sa.CheckConstraint("length(boot_id) > 0", name="ck_sensor_readings_boot_id_nonempty"),
        sa.CheckConstraint(
            "length(calibration_status) > 0", name="ck_sensor_readings_calibration_status_nonempty"
        ),
        sa.ForeignKeyConstraint(
            ["device_id"], ["iot_devices.id"], name="fk_sensor_readings_device_id_iot_devices", ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_sensor_readings"),
        sa.UniqueConstraint(
            "device_id", "boot_id", "sequence", name="uq_sensor_readings_device_boot_sequence"
        ),
        sa.UniqueConstraint(
            "legacy_source", "legacy_record_id", name="uq_sensor_readings_legacy_record"
        ),
    )
    op.create_index(
        "ix_sensor_readings_device_received_at", "sensor_readings", ["device_id", "received_at"]
    )
    op.create_index("ix_sensor_readings_received_at", "sensor_readings", ["received_at"])


def downgrade() -> None:
    op.drop_table("sensor_readings")
    op.drop_table("iot_devices")
    op.drop_table("monitoring_stations")
    # Leave PostGIS installed: it may predate this migration or be used by other schemas.
