from __future__ import annotations

import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import closing
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from urllib.parse import quote

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session, sessionmaker

from app.models import IoTDevice, SensorReading

LEGACY_TABLE = "sensor_readings"
REQUIRED_COLUMNS = {
    "id",
    "device_id",
    "boot_id",
    "sequence",
    "tds_adc_raw",
    "tds_probe_voltage_mv",
    "water_temp_c",
    "temperature_valid",
    "calibration_status",
    "source",
    "received_at_utc",
}
DEVICE_MODEL = "ESP32 DevKit V1"


class LegacySchemaError(ValueError):
    """The SQLite file does not match the inspected legacy reading schema."""


class LegacyReading(BaseModel):
    model_config = ConfigDict(extra="forbid")

    legacy_record_id: int = Field(ge=1)
    device_id: str = Field(min_length=1, max_length=128)
    boot_id: str = Field(min_length=1, max_length=128)
    sequence: int = Field(ge=1)
    tds_adc_raw: int = Field(ge=0, le=4095)
    tds_probe_voltage_mv: Decimal = Field(ge=0, le=3300)
    water_temp_c: Decimal | None = None
    temperature_valid: bool
    calibration_status: str = Field(min_length=1, max_length=64)
    received_at: datetime

    @field_validator("received_at", mode="before")
    @classmethod
    def parse_utc_timestamp(cls, value: Any) -> datetime:
        if isinstance(value, str):
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if not isinstance(value, datetime):
            raise ValueError("received_at_utc must contain an ISO-8601 timestamp")
        if value.tzinfo is None or value.utcoffset() is None:
            # The legacy column is explicitly named received_at_utc.
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_flagged_temperature(self) -> LegacyReading:
        if self.temperature_valid:
            if self.water_temp_c is None or not Decimal("-55") <= self.water_temp_c < Decimal("125"):
                raise ValueError("a valid temperature must be present and in the DS18B20 range")
        return self


@dataclass
class ImportSummary:
    scanned: int = 0
    imported: int = 0
    skipped: int = 0
    duplicates: int = 0
    rejected: int = 0
    would_import: int = 0
    rejection_reasons: dict[str, int] = field(default_factory=dict)

    def as_dict(self, dry_run: bool) -> dict[str, Any]:
        return {
            "mode": "dry-run" if dry_run else "apply",
            "scanned": self.scanned,
            "imported": self.imported,
            "skipped": self.skipped,
            "duplicates": self.duplicates,
            "rejected": self.rejected,
            "would_import": self.would_import if dry_run else None,
            "rejection_reasons": dict(sorted(self.rejection_reasons.items())),
        }


def _connect_read_only(path: Path) -> sqlite3.Connection:
    if not path.is_file():
        raise FileNotFoundError(f"SQLite source does not exist: {path}")
    encoded_path = quote(path.resolve().as_posix(), safe="/:")
    return sqlite3.connect(f"file:{encoded_path}?mode=ro", uri=True)


def inspect_legacy_schema(path: Path) -> dict[str, Any]:
    with closing(_connect_read_only(path)) as connection:
        table_names = [
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        tables: dict[str, Any] = {}
        for table_name in table_names:
            if not table_name.replace("_", "").isalnum():
                raise LegacySchemaError("SQLite table name contains unsupported characters")
            quoted_name = '"' + table_name.replace('"', '""') + '"'
            columns = list(connection.execute(f"PRAGMA table_info({quoted_name})"))
            count = connection.execute(f"SELECT COUNT(*) FROM {quoted_name}").fetchone()[0]
            tables[table_name] = {
                "row_count": count,
                "columns": [
                    {"name": column[1], "type": column[2], "not_null": bool(column[3]), "primary_key": bool(column[5])}
                    for column in columns
                ],
            }
        if LEGACY_TABLE not in tables:
            raise LegacySchemaError(f"Required table '{LEGACY_TABLE}' was not found")
        actual_columns = {column["name"] for column in tables[LEGACY_TABLE]["columns"]}
        missing = REQUIRED_COLUMNS - actual_columns
        if missing:
            raise LegacySchemaError("Legacy sensor_readings schema is missing required columns")
        return {"tables": tables, "reading_row_count": tables[LEGACY_TABLE]["row_count"]}


def _iter_legacy_rows(path: Path, batch_size: int) -> Iterator[list[sqlite3.Row]]:
    connection = _connect_read_only(path)
    try:
        connection.row_factory = sqlite3.Row
        cursor = connection.execute(
            "SELECT id, device_id, boot_id, sequence, tds_adc_raw, tds_probe_voltage_mv, "
            "water_temp_c, temperature_valid, calibration_status, source, received_at_utc "
            "FROM sensor_readings ORDER BY id"
        )
        while batch := cursor.fetchmany(batch_size):
            yield batch
    finally:
        connection.close()


def _validated_reading(row: sqlite3.Row) -> LegacyReading:
    raw_temperature_valid = row["temperature_valid"]
    if raw_temperature_valid not in (0, 1, False, True):
        raise ValueError("temperature_valid must be 0 or 1")
    return LegacyReading.model_validate(
        {
            "legacy_record_id": row["id"],
            "device_id": row["device_id"],
            "boot_id": row["boot_id"],
            "sequence": row["sequence"],
            "tds_adc_raw": row["tds_adc_raw"],
            "tds_probe_voltage_mv": row["tds_probe_voltage_mv"],
            "water_temp_c": row["water_temp_c"],
            "temperature_valid": bool(raw_temperature_valid),
            "calibration_status": row["calibration_status"],
            "received_at": row["received_at_utc"],
        }
    )


def _reject(summary: ImportSummary, error: Exception) -> None:
    summary.rejected += 1
    reason = type(error).__name__
    summary.rejection_reasons[reason] = summary.rejection_reasons.get(reason, 0) + 1


def build_idempotent_reading_insert(
    device_id: Any, record: LegacyReading, legacy_source: str
) -> Any:
    statement = pg_insert(SensorReading).values(
        device_id=device_id,
        boot_id=record.boot_id,
        sequence=record.sequence,
        sampled_at=None,
        received_at=record.received_at,
        tds_adc_raw=record.tds_adc_raw,
        tds_probe_voltage_mv=record.tds_probe_voltage_mv,
        water_temp_c=record.water_temp_c,
        temperature_valid=record.temperature_valid,
        calibration_status=record.calibration_status,
        sample_source="demo_sample",
        legacy_source=legacy_source,
        legacy_record_id=record.legacy_record_id,
    )
    return statement.on_conflict_do_nothing(
        constraint="uq_sensor_readings_device_boot_sequence"
    ).returning(SensorReading.id)


def _insert_batch(
    session: Session,
    records: Sequence[LegacyReading],
    legacy_source: str,
    device_ids: dict[str, Any],
    summary: ImportSummary,
) -> None:
    for record in records:
        device_uuid = device_ids.get(record.device_id)
        if device_uuid is None:
            device_insert = pg_insert(IoTDevice).values(
                external_device_id=record.device_id,
                hardware_model=DEVICE_MODEL,
                status="unknown",
                first_seen_at=record.received_at,
                last_seen_at=record.received_at,
                station_id=None,
            )
            excluded = device_insert.excluded
            session.execute(
                device_insert.on_conflict_do_update(
                    index_elements=[IoTDevice.external_device_id],
                    set_={
                        "first_seen_at": func.least(
                            func.coalesce(IoTDevice.first_seen_at, excluded.first_seen_at),
                            excluded.first_seen_at,
                        ),
                        "last_seen_at": func.greatest(
                            func.coalesce(IoTDevice.last_seen_at, excluded.last_seen_at),
                            excluded.last_seen_at,
                        ),
                    },
                )
            )
            device_uuid = session.execute(
                select(IoTDevice.id).where(IoTDevice.external_device_id == record.device_id)
            ).scalar_one()
            device_ids[record.device_id] = device_uuid
        session.execute(
            update(IoTDevice)
            .where(IoTDevice.id == device_uuid)
            .values(
                first_seen_at=func.least(
                    func.coalesce(IoTDevice.first_seen_at, record.received_at), record.received_at
                ),
                last_seen_at=func.greatest(
                    func.coalesce(IoTDevice.last_seen_at, record.received_at), record.received_at
                ),
            )
        )

        inserted_id = session.execute(
            build_idempotent_reading_insert(device_uuid, record, legacy_source)
        ).scalar_one_or_none()
        if inserted_id is None:
            summary.duplicates += 1
            summary.skipped += 1
        else:
            summary.imported += 1


def run_legacy_import(
    path: Path,
    *,
    dry_run: bool,
    session_factory: sessionmaker[Session] | None = None,
    batch_size: int = 250,
) -> ImportSummary:
    if batch_size < 1 or batch_size > 10_000:
        raise ValueError("batch_size must be between 1 and 10000")
    inspect_legacy_schema(path)
    summary = ImportSummary()
    source_seen: set[tuple[str, str, int]] = set()
    legacy_source = f"sqlite:{path.resolve().as_posix()}"
    device_ids: dict[str, Any] = {}
    active_session_factory = session_factory if not dry_run else None
    if not dry_run and active_session_factory is None:
        raise ValueError("--apply requires a configured PostgreSQL session factory")

    for raw_batch in _iter_legacy_rows(path, batch_size):
        candidates: list[LegacyReading] = []
        for row in raw_batch:
            summary.scanned += 1
            try:
                record = _validated_reading(row)
            except (ValidationError, ValueError, TypeError) as exc:
                _reject(summary, exc)
                continue
            key = (record.device_id, record.boot_id, record.sequence)
            if key in source_seen:
                summary.duplicates += 1
                summary.skipped += 1
                continue
            source_seen.add(key)
            candidates.append(record)

        if dry_run:
            summary.would_import += len(candidates)
        else:
            assert active_session_factory is not None
            with active_session_factory() as session:
                with session.begin():
                    _insert_batch(session, candidates, legacy_source, device_ids, summary)
    return summary
