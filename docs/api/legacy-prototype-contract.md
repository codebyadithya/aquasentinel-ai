# Legacy prototype API contract

The previous working prototype is a local reference, not the Task 01 API implementation. The new platform API currently implements only `/health`.

## Existing routes to preserve as an implementation reference

- `GET /health`
- `POST /api/v1/readings`
- `GET /api/v1/readings`
- `GET /api/v1/readings?limit=10`

The previous development server listened on `0.0.0.0:8000`; its last-known laptop URL was `http://10.84.209.99:8000`. The address is historical and DHCP-dependent. Local docs were at `http://127.0.0.1:8000/docs`.

## ESP32 reading fields

| Field                  | Meaning                                                                      |
| ---------------------- | ---------------------------------------------------------------------------- |
| `device_id`            | Stable device identifier (`AQUASENTINEL_ESP32_01` in the current prototype). |
| `boot_id`              | Identifier generated for a device boot session.                              |
| `sequence`             | Increasing sequence within a boot session.                                   |
| `tds_adc_raw`          | Raw ADC reading; not a calibrated concentration.                             |
| `tds_probe_voltage_mv` | Probe output voltage in millivolts; not calibrated EC.                       |
| `water_temp_c`         | DS18B20 temperature in degrees Celsius, or null when invalid.                |
| `temperature_valid`    | Whether the temperature reading passed firmware validity checks.             |
| `calibration_status`   | `uncalibrated_voltage_only` for the current module.                          |
| `source`               | `demo_sample` for the current demonstration stream.                          |

The JSON shape in `docs/hardware/esp32-prototype.md` uses illustrative values only. Task 02/03 must establish validated schemas and preserve compatibility without treating example values as readings. Duplicate detection should use device, boot session, and sequence semantics.

## Legacy storage

The prior backend/database location was `C:\Users\Adith\Documents\AquaSentinel_IoT_Backend`; its SQLite database is `aquasentinel_readings.db`. This database is a future migration source. It is not copied, modified, migrated, or committed in Task 01. The old Streamlit dashboard and backend remain outside this repository.
