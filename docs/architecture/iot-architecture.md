# IoT architecture

## Device and station model

An `iot_devices` row represents an individual provisioned unit. Its external device ID is unique; the demonstration unit is `AQUASENTINEL_ESP32_01`. Each device has a default sample classification, status, optional hardware/firmware metadata, optional station assignment, first/last contact, last IP, token hash and token lifecycle timestamps. A device can be provisioned with no station. The exhibition device remains unassigned until explicitly associated with a verified station.

`monitoring_stations` stores named station records with optional SRID 4326 point geometry and a coordinate-verification state. `sensor_readings` links to the device and snapshots the assigned station ID at receipt time. The snapshot supports station-filtered history if a device assignment later changes. It is nullable and contains no invented coordinate.

## Authentication and lifecycle

The existing `ADMIN_API_TOKEN` remains a compatibility path for administrative IoT APIs. Human application sessions may also administer devices and stations if the user has the `admin` role. Device provisioning returns an individual random `as1_` token once; PostgreSQL stores only its SHA-256 digest. Token rotation replaces the digest and returns the new token once. Device Bearer tokens are accepted only for an active device and must authenticate the same external ID supplied in the payload. Human authentication and session rules are documented in `user-authentication.md`.

The admin token remains temporary machine administration, not a human identity. The application now uses separate persisted user sessions and role checks; see `docs/architecture/user-authentication.md`. Do not expose the development API to public networks.

## Reading flow

ESP32 -> phone hotspot Wi-Fi -> authenticated FastAPI `POST /api/v1/readings` -> schema/range checks -> PostgreSQL idempotent insert -> device contact update -> post-commit telemetry event -> authenticated WebSocket subscribers.

The API accepts the existing JSON contract and optional sampled time, station, firmware, hardware and Wi-Fi RSSI fields. It assigns `received_at` on the server. `device_id + boot_id + sequence` is the idempotency key. A repeat returns `duplicate: true` and does not emit another event. A newly accepted record is published only after the database commit succeeds.

The ESP32 retry queue holds at most four measurements in RAM and reuses each measurement's original boot/sequence identifiers. Retries are bounded. It is not durable across power loss.

## Freshness and quality

Health is computed from last successful authenticated contact using configurable thresholds: online through 15 seconds, stale after 15 through 60 seconds, offline after 60 seconds. Administratively disabled or decommissioned devices report disabled. Registration alone never sets a device online. Every authenticated, valid request, including an idempotent duplicate, refreshes last contact. The default thresholds are configurable in `.env`.

ADC raw codes are limited to 0–4095, probe voltage to 0–3300 mV, and temperature to the DS18B20 range. Invalid temperature is preserved as invalid and flagged in quality metadata. Probe voltage is not calibrated EC or TDS. Device sample source must match its provisioned classification; the current device is `demo_sample`.

## Real-time event delivery

`TelemetryHub` is an in-process publisher interface with bounded per-client queues. A slow client drops its oldest queued event rather than blocking ingestion. The browser WebSocket uses its HTTP-only user-session cookie and validates the web Origin. The temporary `TELEMETRY_WS_DEV_TOKEN` protocol is accepted only in development and is never placed in the URL. The endpoint sends periodic heartbeat messages and removes subscribers on disconnect. This in-process hub supports one API process; it is not durable. Use Redis or another broker only if multi-process fan-out becomes necessary.
