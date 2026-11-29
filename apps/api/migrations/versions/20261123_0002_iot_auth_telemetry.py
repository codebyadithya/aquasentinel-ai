"""Add device provisioning, station lifecycle, and telemetry metadata.

Revision ID: 20261123_0002
Revises: 20261123_0001
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "20261123_0002"
down_revision: str | Sequence[str] | None = "20261123_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("iot_devices", sa.Column("device_name", sa.String(200), nullable=True))
    op.add_column(
        "iot_devices",
        sa.Column("sample_source", sa.String(32), server_default="demo_sample", nullable=False),
    )
    op.add_column("iot_devices", sa.Column("auth_token_hash", sa.String(64), nullable=True))
    op.add_column("iot_devices", sa.Column("token_issued_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("iot_devices", sa.Column("token_revoked_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("iot_devices", sa.Column("last_ip", sa.String(45), nullable=True))
    # Task 02's naming convention prefixed its explicit name a second time.
    op.drop_constraint(op.f("ck_iot_devices_ck_iot_devices_status"), "iot_devices", type_="check")
    op.create_check_constraint(
        op.f("ck_iot_devices_status"),
        "iot_devices",
        "status IN ('unknown', 'active', 'inactive', 'disabled', 'decommissioned')",
    )
    op.create_check_constraint(
        op.f("ck_iot_devices_sample_source_allowed"),
        "iot_devices",
        "sample_source IN ('demo_sample', 'field_sample', 'laboratory_sample', 'simulated')",
    )
    op.create_unique_constraint("uq_iot_devices_auth_token_hash", "iot_devices", ["auth_token_hash"])

    op.create_check_constraint(
        op.f("ck_monitoring_stations_operational_status"),
        "monitoring_stations",
        "operational_status IN ('planned', 'active', 'inactive', 'decommissioned')",
    )

    op.add_column("sensor_readings", sa.Column("station_id", sa.Uuid(as_uuid=True), nullable=True))
    op.add_column("sensor_readings", sa.Column("wifi_rssi_dbm", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "fk_sensor_readings_station_id_monitoring_stations",
        "sensor_readings",
        "monitoring_stations",
        ["station_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        op.f("ck_sensor_readings_wifi_rssi_range"),
        "sensor_readings",
        "wifi_rssi_dbm IS NULL OR (wifi_rssi_dbm >= -127 AND wifi_rssi_dbm <= 0)",
    )
    op.create_index(
        "ix_sensor_readings_station_received_at",
        "sensor_readings",
        ["station_id", "received_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_sensor_readings_station_received_at", table_name="sensor_readings")
    op.drop_constraint(op.f("ck_sensor_readings_wifi_rssi_range"), "sensor_readings", type_="check")
    op.drop_constraint(
        "fk_sensor_readings_station_id_monitoring_stations", "sensor_readings", type_="foreignkey"
    )
    op.drop_column("sensor_readings", "wifi_rssi_dbm")
    op.drop_column("sensor_readings", "station_id")

    op.drop_constraint(
        op.f("ck_monitoring_stations_operational_status"), "monitoring_stations", type_="check"
    )
    op.execute("UPDATE iot_devices SET status = 'inactive' WHERE status = 'disabled'")
    op.drop_constraint("uq_iot_devices_auth_token_hash", "iot_devices", type_="unique")
    op.drop_constraint(op.f("ck_iot_devices_sample_source_allowed"), "iot_devices", type_="check")
    op.drop_constraint(op.f("ck_iot_devices_status"), "iot_devices", type_="check")
    op.create_check_constraint(
        op.f("ck_iot_devices_ck_iot_devices_status"),
        "iot_devices",
        "status IN ('unknown', 'active', 'inactive', 'decommissioned')",
    )
    for column in (
        "last_ip",
        "token_revoked_at",
        "token_issued_at",
        "auth_token_hash",
        "sample_source",
        "device_name",
    ):
        op.drop_column("iot_devices", column)
