# IoT, device, and station API

Base URL for local development: `http://127.0.0.1:8000`. Read/inspection endpoints accept an authenticated human admin/operator/viewer session or the legacy `Authorization: Bearer <ADMIN_API_TOKEN>` credential. Mutating management endpoints accept an admin session with `X-CSRF-Token` or the compatibility admin Bearer credential. Device ingestion remains an individual `Authorization: Bearer <DEVICE_TOKEN>`. The API never returns stored token hashes. See `auth-users-dashboard.md` for browser sessions. Use HTTPS when deploying beyond a trusted local development network.

Illustrative examples below use fabricated identifiers and readings only to explain the request format. They are not measured AquaSentinel observations.

## Device administration

### `POST /api/v1/admin/devices`

Provision a device and issue one individual token. The token appears once in the response; store it immediately in the ignored device `secrets.h`.

```json
{
  "device_id": "AQUASENTINEL_ESP32_01",
  "device_name": "AquaSentinel ESP32 demonstration device",
  "hardware_model": "ESP32 DevKit V1 + TDS Meter V1.0 + DS18B20",
  "firmware_version": "1.1.0",
  "sample_source": "demo_sample",
  "station_id": null
}
```

`201` returns the device fields and `device_token`. Duplicate external IDs return `409`.

### `GET /api/v1/devices`, `GET /api/v1/devices/{device_id}`

List and retrieve non-deleted devices by external device ID. Responses include station association and contact metadata, never token/hash data.

### `PATCH /api/v1/admin/devices/{device_id}`

Update name, hardware/firmware metadata, sample classification, status or station assignment. Device status supports active, inactive, disabled and decommissioned. Station assignment may be null.

### `POST /api/v1/admin/devices/{device_id}/token/rotate`

Replace the current token and return the replacement once. The prior token becomes invalid immediately.

### `POST /api/v1/admin/devices/{device_id}/token/revoke`

Invalidate the current token. Response is `204`; the device must be rotated/provisioned before it can authenticate again.

### `GET /api/v1/devices/{device_id}/health`

Return current computed status, last contact, seconds since contact, last IP, most recent sequence/time and RSSI when available. Thresholds are configured by `DEVICE_ONLINE_SECONDS` and `DEVICE_STALE_SECONDS`.

## Station administration

All station routes require admin authorization.

- `POST /api/v1/stations` creates a station. `station_code`, `name`, and `station_type` are required. Location is optional; longitude and latitude must be supplied together. Coordinate state defaults to `unverified`.
- `GET /api/v1/stations` lists active records.
- `GET /api/v1/stations/{station_uuid}` returns a station including associated external device IDs.
- `PATCH /api/v1/stations/{station_uuid}` changes editable metadata, status, paired coordinates, or coordinate-verification status.
- `DELETE /api/v1/stations/{station_uuid}` soft-deletes and decommissions the station.

Verified coordinates require a supplied point. Coordinates must be field-verified before marking them verified. No demonstration coordinate is seeded.

Example station body (illustrative and deliberately unlocated):

```json
{
  "station_code": "EXAMPLE-CANDIDATE-01",
  "name": "Candidate monitoring location",
  "station_type": "candidate",
  "status": "planned",
  "longitude": null,
  "latitude": null,
  "coordinate_verification_status": "unverified"
}
```

## Sensor ingestion

### `POST /api/v1/readings`

Requires the provisioned device's Bearer token. The authenticated external ID must equal `device_id` in the payload. Existing firmware fields remain compatible; `sampled_at_utc`, `station_id`, `firmware_version`, `hardware_model`, and `wifi_rssi_dbm` are optional.

```json
{
  "device_id": "AQUASENTINEL_ESP32_01",
  "boot_id": "EXAMPLE_BOOT_SESSION",
  "sequence": 1,
  "tds_adc_raw": 245,
  "tds_probe_voltage_mv": 344,
  "water_temp_c": 25.31,
  "temperature_valid": true,
  "calibration_status": "uncalibrated_voltage_only",
  "source": "demo_sample",
  "sampled_at_utc": "2026-11-23T12:00:00Z",
  "station_id": null,
  "firmware_version": "1.1.0",
  "hardware_model": "ESP32 DevKit V1 + TDS Meter V1.0 + DS18B20",
  "wifi_rssi_dbm": -54
}
```

The server generates `received_at_utc`. `201` indicates a new stored reading; `200` indicates an idempotent duplicate. Both responses include `accepted`, `duplicate`, `device_id`, `sequence`, and the original receipt timestamp. Invalid credentials return `401`; authenticated payload/device mismatch returns `403`; invalid readings or station mismatch return `422`; inactive station association returns `409`.

ADC is constrained to 0–4095; voltage to 0–3300 mV; valid temperature must be present and within `[-55, 125)` Celsius. Supported source values are `demo_sample`, `field_sample`, `laboratory_sample`, and `simulated`, and must match the device's provisioned classification. The current device is `demo_sample`. No EC/TDS value is inferred from voltage.

### `GET /api/v1/readings`

Requires admin authorization. Optional query parameters: `device_id`, `station_id` (station UUID), `received_from`, `received_to` (timezone-qualified), `source`, and `limit` (1–500; default 50). Results are newest-first.

## Real-time telemetry

### `WS /api/v1/telemetry/ws`

The browser endpoint authenticates the HTTP-only user session cookie and validates `Origin`. In `APP_ENV=development`, a separately configured `TELEMETRY_WS_DEV_TOKEN` is still supported for development tools through the `aquasentinel.auth.<credential>` handshake subprotocol. It is rejected outside development and never sent in a URL. See `docs/api/auth-users-dashboard.md` for session behavior.

Events use `sensor.reading.accepted` and include reading/device/station IDs, boot and sequence, source metadata, sensor fields and server receipt time. `heartbeat` messages are emitted during idle periods. Each connected client has a bounded 32-event queue; slow clients lose oldest queued events without delaying ingestion. A duplicate reading does not publish a second event.
