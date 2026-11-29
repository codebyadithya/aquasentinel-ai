# Legacy SQLite migration preparation

## Source inspection

The legacy database is at `C:\Users\Adith\Documents\AquaSentinel_IoT_Backend\aquasentinel_readings.db`. It was inspected read-only. The old database and Streamlit application remain untouched.

Observed source schema:

| Column                 | SQLite type           | Meaning in the source                                  |
| ---------------------- | --------------------- | ------------------------------------------------------ |
| `id`                   | `INTEGER PRIMARY KEY` | Legacy row identifier.                                 |
| `device_id`            | `TEXT NOT NULL`       | External prototype device identifier.                  |
| `boot_id`              | `TEXT NOT NULL`       | Firmware boot-session identifier.                      |
| `sequence`             | `INTEGER NOT NULL`    | Sequence within a boot session.                        |
| `tds_adc_raw`          | `INTEGER NOT NULL`    | Raw ADC code.                                          |
| `tds_probe_voltage_mv` | `REAL NOT NULL`       | Probe output in millivolts, not calibrated EC/TDS.     |
| `water_temp_c`         | `REAL NULL`           | Temperature value; interpret with `temperature_valid`. |
| `temperature_valid`    | `INTEGER NOT NULL`    | SQLite 0/1 validity flag.                              |
| `calibration_status`   | `TEXT NOT NULL`       | Calibration state.                                     |
| `source`               | `TEXT NOT NULL`       | Source category.                                       |
| `received_at_utc`      | `TEXT NOT NULL`       | ISO-8601 receipt timestamp including UTC offset.       |

The file contains one `sensor_readings` table and 921 records. All use device ID `AQUASENTINEL_ESP32_01`, source `demo_sample`, and calibration status `uncalibrated_voltage_only`. There are three boot IDs: `42A52238`, `829F52FE`, and `886BCA40`; sequence values range from 1 to 707 across sessions. The observed timestamp range is 2026-11-22 14:29:53.885+00:00 through 2026-11-22 16:15:56.428+00:00. One row is explicitly flagged with invalid temperature; no source row with a true validity flag lacks a temperature. These are source-database facts, not field-monitoring claims.

## Read-only schema inspection and dry-run

With the API dependencies installed, inspect the actual columns without changing the source:

```powershell
python -m app.cli.import_legacy_sqlite --sqlite-path "C:\Users\Adith\Documents\AquaSentinel_IoT_Backend\aquasentinel_readings.db" --dry-run --inspect-only
```

Validate and count source rows in batches without opening a PostgreSQL session:

```powershell
python -m app.cli.import_legacy_sqlite --sqlite-path "C:\Users\Adith\Documents\AquaSentinel_IoT_Backend\aquasentinel_readings.db" --dry-run
```

The dry-run reports scanned, would-import, skipped/duplicate, rejected, and rejection-reason counts. It does not query the PostgreSQL target, so target-side duplicates can only be confirmed during apply. `skipped` is the count of duplicate rows and overlaps `duplicates`.

## Explicit import

After reviewing the dry-run and backing up the target database, execute the import only when explicitly intended:

```powershell
python -m app.cli.import_legacy_sqlite --sqlite-path "C:\Users\Adith\Documents\AquaSentinel_IoT_Backend\aquasentinel_readings.db" --apply
```

The utility opens SQLite in read-only mode, validates the discovered schema and each row, imports in batches, and uses PostgreSQL `ON CONFLICT DO NOTHING` against device/boot/sequence. It registers the existing device with no station assignment, preserves the receipt time and legacy row ID, retains calibration status, and writes source `demo_sample`. It does not derive sampled-at time when absent. Repeated apply is idempotent; conflicts count as skipped duplicates. Invalid rows count as rejected. No real import was executed during Task 02.

The importer was validated with a temporary SQLite fixture containing clearly synthetic test rows. Docker/PostgreSQL were unavailable, so the apply path and target-side uniqueness were not integration-tested against a live database; the migration/import commands remain pending a local PostGIS service.
