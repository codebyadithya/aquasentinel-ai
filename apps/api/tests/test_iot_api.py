from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy import select

from app.api import readings as readings_api
from app.core.config import Settings, settings
from app.models import IoTDevice, SensorReading
from app.security.tokens import generate_device_token, token_digest

ADMIN = "test-admin-secret-that-is-not-a-real-credential"


def admin_headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {ADMIN}"}


def provision(client: TestClient, monkeypatch) -> tuple[dict, str]:
    monkeypatch.setattr(settings, "admin_api_token", SecretStr(ADMIN))
    response = client.post(
        "/api/v1/admin/devices",
        headers=admin_headers(),
        json={
            "device_id": "AQUASENTINEL_ESP32_01",
            "device_name": "Exhibition prototype",
            "hardware_model": "ESP32 DevKit V1 + TDS Meter V1.0 + DS18B20",
            "sample_source": "demo_sample",
        },
    )
    assert response.status_code == 201, response.text
    data = response.json()
    return data, data["device_token"]


def legacy_payload(**overrides) -> dict:
    payload = {
        "device_id": "AQUASENTINEL_ESP32_01",
        "boot_id": "BOOTTEST1",
        "sequence": 1,
        "tds_adc_raw": 245,
        "tds_probe_voltage_mv": 344,
        "water_temp_c": 25.31,
        "temperature_valid": True,
        "calibration_status": "uncalibrated_voltage_only",
        "source": "demo_sample",
    }
    payload.update(overrides)
    return payload


def test_provisioning_returns_one_time_plaintext_and_stores_only_hash(client, monkeypatch, test_database):
    data, token = provision(client, monkeypatch)
    assert data["device_token"] == token
    assert len(token) > 40
    assert "auth_token_hash" not in data
    with test_database() as session:
        device = session.scalar(select(IoTDevice))
        assert device is not None
        assert device.auth_token_hash == token_digest(token)
        assert device.auth_token_hash != token
        assert device.station_id is None
        assert device.sample_source == "demo_sample"
        assert device.last_seen_at is None


def test_authenticated_legacy_reading_is_persisted_and_retry_is_idempotent(
    client, monkeypatch, test_database
):
    _, token = provision(client, monkeypatch)
    events = []

    def publish_after_commit(event):
        with test_database() as session:
            assert len(session.scalars(select(SensorReading)).all()) == 1
        events.append(event)

    monkeypatch.setattr(readings_api.telemetry_hub, "publish", publish_after_commit)
    headers = {"Authorization": f"Bearer {token}"}

    response = client.post("/api/v1/readings", headers=headers, json=legacy_payload())
    assert response.status_code == 201, response.text
    first = response.json()
    assert first["accepted"] is True and first["duplicate"] is False
    assert first["received_at_utc"].endswith("Z") or "+00:00" in first["received_at_utc"]
    assert len(events) == 1

    duplicate = client.post("/api/v1/readings", headers=headers, json=legacy_payload())
    assert duplicate.status_code == 200, duplicate.text
    assert duplicate.json()["duplicate"] is True
    assert duplicate.json()["received_at_utc"] == first["received_at_utc"]
    assert len(events) == 1

    with test_database() as session:
        rows = session.scalars(select(SensorReading)).all()
        device = session.scalar(select(IoTDevice))
        assert len(rows) == 1
        assert rows[0].sample_source == "demo_sample"
        assert rows[0].calibration_status == "uncalibrated_voltage_only"
        assert rows[0].station_id is None
        assert device.last_seen_at is not None
        assert device.last_ip is not None


def test_optional_fields_and_invalid_measurements(client, monkeypatch):
    _, token = provision(client, monkeypatch)
    events = []
    monkeypatch.setattr(readings_api.telemetry_hub, "publish", events.append)
    headers = {"Authorization": f"Bearer {token}"}
    extended = legacy_payload(
        sequence=2,
        sampled_at_utc="2026-11-23T12:00:00Z",
        firmware_version="1.1.0",
        hardware_model="ESP32 DevKit V1 + TDS Meter V1.0 + DS18B20",
        wifi_rssi_dbm=-54,
    )
    response = client.post("/api/v1/readings", headers=headers, json=extended)
    assert response.status_code == 201, response.text
    assert len(events) == 1
    events.clear()

    invalid_inputs = [
        legacy_payload(sequence=3, tds_adc_raw=4096),
        legacy_payload(sequence=4, tds_probe_voltage_mv=3300.01),
        legacy_payload(sequence=5, water_temp_c=130),
        legacy_payload(sequence=6, temperature_valid=False, water_temp_c=-60),
        legacy_payload(sequence=7, source="unverified"),
        legacy_payload(sequence=8, temperature_valid=True, water_temp_c=None),
        legacy_payload(sequence=9, sampled_at_utc="2026-11-23T12:00:00"),
    ]
    for payload in invalid_inputs:
        result = client.post("/api/v1/readings", headers=headers, json=payload)
        assert result.status_code == 422, (payload, result.text)
    assert events == []


def test_authentication_missing_invalid_mismatch_disabled_and_revocation(client, monkeypatch):
    _, token = provision(client, monkeypatch)
    assert client.post("/api/v1/readings", json=legacy_payload()).status_code == 401
    assert client.post(
        "/api/v1/readings",
        headers={"Authorization": "Bearer wrong"},
        json=legacy_payload(),
    ).status_code == 401
    valid_headers = {"Authorization": f"Bearer {token}"}
    assert client.post(
        "/api/v1/readings", headers=valid_headers, json=legacy_payload(device_id="OTHER_DEVICE")
    ).status_code == 403

    disabled = client.patch(
        "/api/v1/admin/devices/AQUASENTINEL_ESP32_01",
        headers=admin_headers(),
        json={"status": "disabled"},
    )
    assert disabled.status_code == 200
    assert client.post("/api/v1/readings", headers=valid_headers, json=legacy_payload()).status_code == 401

    client.patch(
        "/api/v1/admin/devices/AQUASENTINEL_ESP32_01",
        headers=admin_headers(),
        json={"status": "active"},
    )
    revoked = client.post(
        "/api/v1/admin/devices/AQUASENTINEL_ESP32_01/token/revoke", headers=admin_headers()
    )
    assert revoked.status_code == 204
    assert client.post("/api/v1/readings", headers=valid_headers, json=legacy_payload()).status_code == 401


def test_token_rotation_and_device_inspection_do_not_expose_hash(client, monkeypatch, caplog):
    _, old_token = provision(client, monkeypatch)
    rotated = client.post(
        "/api/v1/admin/devices/AQUASENTINEL_ESP32_01/token/rotate", headers=admin_headers()
    )
    assert rotated.status_code == 200
    new_token = rotated.json()["device_token"]
    assert new_token != old_token
    detail = client.get("/api/v1/devices/AQUASENTINEL_ESP32_01", headers=admin_headers())
    assert detail.status_code == 200
    assert "auth_token_hash" not in detail.text
    assert new_token not in detail.text
    assert client.get("/api/v1/devices", headers=admin_headers()).status_code == 200
    assert new_token not in caplog.text


def test_admin_access_is_rejected_when_not_configured(client, monkeypatch):
    monkeypatch.setattr(settings, "admin_api_token", None)
    assert client.get("/api/v1/devices").status_code == 401
    assert client.get("/api/v1/devices", headers={"Authorization": f"Bearer {ADMIN}"}).status_code == 401
    assert client.post("/api/v1/stations", json={}).status_code == 503


def test_stations_are_optional_unlocated_and_admin_managed(client, monkeypatch):
    monkeypatch.setattr(settings, "admin_api_token", SecretStr(ADMIN))
    created = client.post(
        "/api/v1/stations",
        headers=admin_headers(),
        json={
            "station_code": "DEMO-UNLOCATED",
            "name": "Demonstration station",
            "station_type": "demonstration",
            "status": "planned",
        },
    )
    assert created.status_code == 201, created.text
    station = created.json()
    assert station["longitude"] is None and station["latitude"] is None
    assert station["coordinate_verification_status"] == "unverified"
    assert client.get("/api/v1/stations", headers=admin_headers()).status_code == 200
    assert client.get(f"/api/v1/stations/{station['id']}", headers=admin_headers()).status_code == 200
    assert client.delete(f"/api/v1/stations/{station['id']}", headers=admin_headers()).status_code == 204


def test_station_assignment_is_explicit_and_included_in_reading(client, monkeypatch):
    _, token = provision(client, monkeypatch)
    created = client.post(
        "/api/v1/stations",
        headers=admin_headers(),
        json={
            "station_code": "VERIFIED-ASSIGNMENT-RECORD",
            "name": "Unlocated station record",
            "station_type": "demonstration",
            "status": "active",
        },
    )
    assert created.status_code == 201, created.text
    station_id = created.json()["id"]
    assigned = client.patch(
        "/api/v1/admin/devices/AQUASENTINEL_ESP32_01",
        headers=admin_headers(),
        json={"station_id": station_id},
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["station_id"] == station_id
    reading = client.post(
        "/api/v1/readings",
        headers={"Authorization": f"Bearer {token}"},
        json=legacy_payload(),
    )
    assert reading.status_code == 201, reading.text
    mismatch = client.post(
        "/api/v1/readings",
        headers={"Authorization": f"Bearer {token}"},
        json=legacy_payload(sequence=2, station_id=str(uuid4())),
    )
    assert mismatch.status_code == 422
    listed_station = client.get(f"/api/v1/stations/{station_id}", headers=admin_headers())
    assert listed_station.json()["device_ids"] == ["AQUASENTINEL_ESP32_01"]


def test_duplicate_device_id_and_station_coordinate_validation(client, monkeypatch):
    provision(client, monkeypatch)
    duplicate = client.post(
        "/api/v1/admin/devices",
        headers=admin_headers(),
        json={"device_id": "AQUASENTINEL_ESP32_01"},
    )
    assert duplicate.status_code == 409
    invalid_station = client.post(
        "/api/v1/stations",
        headers=admin_headers(),
        json={
            "station_code": "INVALID",
            "name": "Invalid verified station",
            "station_type": "candidate",
            "coordinate_verification_status": "verified",
        },
    )
    assert invalid_station.status_code == 422


def test_reading_list_is_admin_protected_and_filtered(client, monkeypatch):
    _, token = provision(client, monkeypatch)
    client.post(
        "/api/v1/readings",
        headers={"Authorization": f"Bearer {token}"},
        json=legacy_payload(),
    )
    assert client.get("/api/v1/readings").status_code == 401
    result = client.get(
        "/api/v1/readings?device_id=AQUASENTINEL_ESP32_01&source=demo_sample&limit=10",
        headers=admin_headers(),
    )
    assert result.status_code == 200, result.text
    assert len(result.json()) == 1
    assert result.json()[0]["tds_probe_voltage_mv"] == 344.0


def test_device_health_freshness_thresholds(monkeypatch):
    from app.services.device_health import calculate_device_health

    monkeypatch.setattr(settings, "device_online_seconds", 15)
    monkeypatch.setattr(settings, "device_stale_seconds", 60)
    now = datetime.now(UTC)
    base = IoTDevice(external_device_id="HEALTH", status="active", last_seen_at=now)
    assert calculate_device_health(base, now=now)["status"] == "online"
    base.last_seen_at = now - timedelta(seconds=30)
    assert calculate_device_health(base, now=now)["status"] == "stale"
    base.last_seen_at = now - timedelta(seconds=90)
    assert calculate_device_health(base, now=now)["status"] == "offline"
    base.last_seen_at = None
    assert calculate_device_health(base, now=now)["status"] == "never_connected"
    base.last_seen_at = now - timedelta(seconds=90)
    assert calculate_device_health(base, now=now)["status"] == "offline"
    base.status = "disabled"
    assert calculate_device_health(base, now=now)["status"] == "disabled"


def test_token_generation_is_random_and_only_hash_is_persisted():
    first, second = generate_device_token(), generate_device_token()
    assert first.startswith("as1_") and second.startswith("as1_")
    assert first != second
    assert token_digest(first) != first


def test_configured_administration_credentials_require_entropy_length():
    with pytest.raises(ValidationError):
        Settings(admin_api_token=SecretStr("short"))
    with pytest.raises(ValidationError):
        Settings(telemetry_ws_dev_token=SecretStr("short"))
