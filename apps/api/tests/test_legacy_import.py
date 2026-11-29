import sqlite3
from pathlib import Path

import pytest

from app.services.legacy_sqlite_import import (
    LegacySchemaError,
    inspect_legacy_schema,
    run_legacy_import,
)


CREATE_FIXTURE_TABLE = """
CREATE TABLE sensor_readings (
    id INTEGER PRIMARY KEY,
    device_id TEXT NOT NULL,
    boot_id TEXT NOT NULL,
    sequence INTEGER NOT NULL,
    tds_adc_raw INTEGER NOT NULL,
    tds_probe_voltage_mv REAL NOT NULL,
    water_temp_c REAL,
    temperature_valid INTEGER NOT NULL,
    calibration_status TEXT NOT NULL,
    source TEXT NOT NULL,
    received_at_utc TEXT NOT NULL
)
"""


def make_legacy_fixture(path: Path) -> None:
    with sqlite3.connect(path) as connection:
        connection.execute(CREATE_FIXTURE_TABLE)
        connection.executemany(
            "INSERT INTO sensor_readings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (1, "fixture-device", "fixture-boot-a", 1, 100, 500.0, 20.0, 1, "uncalibrated_voltage_only", "demo_sample", "2026-01-01T00:00:00.123+00:00"),
                (2, "fixture-device", "fixture-boot-a", 1, 101, 501.0, 20.1, 1, "uncalibrated_voltage_only", "demo_sample", "2026-01-01T00:00:01+00:00"),
                (3, "fixture-device", "fixture-boot-b", 1, 4096, 510.0, 20.2, 1, "uncalibrated_voltage_only", "demo_sample", "2026-01-01T00:00:02+00:00"),
                (4, "fixture-device", "fixture-boot-b", 2, 100, 500.0, None, 1, "uncalibrated_voltage_only", "demo_sample", "2026-01-01T00:00:03+00:00"),
                (5, "fixture-device", "fixture-boot-b", 3, 200, 1500.0, 200.0, 0, "uncalibrated_voltage_only", "demo_sample", "2026-01-01T00:00:04Z"),
            ],
        )


def test_schema_inspection_reports_actual_fixture_tables_and_columns(tmp_path: Path) -> None:
    source = tmp_path / "legacy-fixture.sqlite3"
    make_legacy_fixture(source)

    result = inspect_legacy_schema(source)

    assert result["reading_row_count"] == 5
    assert {column["name"] for column in result["tables"]["sensor_readings"]["columns"]} >= {
        "id",
        "received_at_utc",
        "tds_probe_voltage_mv",
    }


def test_dry_run_counts_valid_rows_duplicates_and_rejections_without_writes(tmp_path: Path) -> None:
    source = tmp_path / "legacy-fixture.sqlite3"
    make_legacy_fixture(source)
    before = source.read_bytes()
    factory_called = False

    def should_not_connect():
        nonlocal factory_called
        factory_called = True
        raise AssertionError("dry-run must not open a PostgreSQL session")

    result = run_legacy_import(
        source,
        dry_run=True,
        session_factory=should_not_connect,
        batch_size=2,
    )

    assert result.scanned == 5
    assert result.would_import == 2
    assert result.duplicates == result.skipped == 1
    assert result.rejected == 2
    assert result.imported == 0
    assert factory_called is False
    assert source.read_bytes() == before


def test_apply_requires_explicit_session_factory(tmp_path: Path) -> None:
    source = tmp_path / "legacy-fixture.sqlite3"
    make_legacy_fixture(source)

    with pytest.raises(ValueError, match="configured PostgreSQL"):
        run_legacy_import(source, dry_run=False)


def test_unknown_source_schema_is_rejected(tmp_path: Path) -> None:
    source = tmp_path / "wrong.sqlite3"
    with sqlite3.connect(source) as connection:
        connection.execute("CREATE TABLE unrelated (id INTEGER PRIMARY KEY)")

    with pytest.raises(LegacySchemaError, match="Required table"):
        inspect_legacy_schema(source)
