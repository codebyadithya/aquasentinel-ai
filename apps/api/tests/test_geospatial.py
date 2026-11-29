from datetime import UTC, datetime
from decimal import Decimal
import pytest
from fastapi import HTTPException
from pydantic import SecretStr
from sqlalchemy import select
from uuid import UUID

from app.core.config import settings
from app.models import IoTDevice, MonitoringStation, SensorReading, StudyArea
from app.services.geojson_validation import validate_study_area_geojson

ADMIN_TOKEN = "task06-admin-token-with-more-than-32-characters"


def polygon_geojson(coords=None):
    return {
        "type": "Polygon",
        "coordinates": coords
        or [[[74.80, 12.80], [74.90, 12.80], [74.90, 12.90], [74.80, 12.90], [74.80, 12.80]]],
    }


def csrf_headers(client):
    return {"X-CSRF-Token": client.get("/api/v1/auth/csrf").json()["csrf_token"]}


def login_admin(client, factory):
    from app.models import User
    from app.security.passwords import hash_password

    with factory() as session:
        session.add(
            User(
                email="geo-admin@example.test",
                full_name="Geospatial Administrator",
                password_hash=hash_password("Geo-Test-Administrator-2026!"),
                role="admin",
                is_active=True,
                must_change_password=False,
            )
        )
        session.commit()
    csrf = csrf_headers(client)
    response = client.post(
        "/api/v1/auth/login",
        headers=csrf,
        json={"email": "geo-admin@example.test", "password": "Geo-Test-Administrator-2026!"},
    )
    assert response.status_code == 200, response.text


def test_geojson_polygon_is_normalized_without_modifying_coordinates():
    result = validate_study_area_geojson(polygon_geojson())
    assert result.geom_type == "MultiPolygon"
    assert result.bounds == (74.8, 12.8, 74.9, 12.9)


@pytest.mark.parametrize(
    "geojson",
    [
        {"type": "Point", "coordinates": [74.9, 12.9]},
        {"type": "Polygon", "coordinates": [[[74, 12], [75, 12], [75, 13], [74, 13]]]},
        {
            "type": "Polygon",
            "coordinates": [[[74, 12], [75, 13], [75, 12], [74, 13], [74, 12]]],
        },
        {
            "type": "Polygon",
            "crs": {"type": "name", "properties": {"name": "EPSG:3857"}},
            "coordinates": [[[74, 12], [75, 12], [75, 13], [74, 13], [74, 12]]],
        },
        {
            "type": "Polygon",
            "coordinates": [[[181, 12], [182, 12], [182, 13], [181, 13], [181, 12]]],
        },
    ],
)
def test_invalid_or_non_wgs84_geojson_is_rejected(geojson):
    with pytest.raises(HTTPException) as error:
        validate_study_area_geojson(geojson)
    assert error.value.status_code == 422


def test_geojson_feature_collection_requires_single_supported_feature():
    collection = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "geometry": polygon_geojson(), "properties": {}},
            {"type": "Feature", "geometry": polygon_geojson(), "properties": {}},
        ],
    }
    with pytest.raises(HTTPException, match="exactly one"):
        validate_study_area_geojson(collection)


def test_import_verification_activation_and_station_geojson(client, test_database, monkeypatch):
    monkeypatch.setattr(settings, "admin_api_token", None)
    assert client.get("/api/v1/study-areas").status_code == 401
    assert client.post("/api/v1/study-areas/import", json={}).status_code == 503
    login_admin(client, test_database)

    headers = csrf_headers(client)
    imported = client.post(
        "/api/v1/study-areas/import",
        headers=headers,
        json={
            "name": "Test-only sourced area",
            "slug": "test-only-area",
            "source_name": "Temporary synthetic test fixture",
            "source_publisher": "Automated test",
            "licence": "Test data only; not a real study boundary",
            "processing_method": "Synthetic polygon created inside this isolated test",
            "verification_status": "provisional",
            "geojson": polygon_geojson(),
        },
    )
    assert imported.status_code == 201, imported.text
    area_id = imported.json()["id"]
    assert imported.json()["geometry"]["type"] == "MultiPolygon"
    assert imported.json()["is_active"] is False

    verified = client.post(
        f"/api/v1/study-areas/{area_id}/verify",
        headers=csrf_headers(client),
        json={"verification_method": "Test-only verification workflow check"},
    )
    assert verified.status_code == 200, verified.text
    assert verified.json()["verification_status"] == "verified"
    assert verified.json()["verified_at"] is not None
    activated = client.patch(
        f"/api/v1/study-areas/{area_id}/active?active=true",
        headers=csrf_headers(client),
    )
    assert activated.status_code == 200
    assert activated.json()["is_active"] is True

    station = client.post(
        "/api/v1/stations",
        headers=csrf_headers(client),
        json={
            "station_code": "MAP-TEST-POINT",
            "name": "Synthetic test station",
            "station_type": "test",
            "status": "planned",
            "longitude": 74.85,
            "latitude": 12.85,
        },
    )
    assert station.status_code == 201, station.text
    assert station.json()["coordinate_verification_status"] == "unverified"
    station_id = station.json()["id"]
    map_default = client.get("/api/v1/geospatial/stations")
    assert map_default.status_code == 200
    assert map_default.json()["features"] == []
    unverified_response = client.get("/api/v1/geospatial/stations?include_unverified=true")
    assert unverified_response.status_code == 200
    assert unverified_response.json()["features"][0]["properties"]["coordinate_verification_status"] == "unverified"

    verify_station = client.post(
        f"/api/v1/stations/{station_id}/verify-coordinates",
        headers=csrf_headers(client),
        json={
            "source": "Test-only coordinate source",
            "method": "Automated test fixture; not a real station",
        },
    )
    assert verify_station.status_code == 200
    map_response = client.get("/api/v1/geospatial/stations?west=74.8&south=12.8&east=75&north=13")
    assert map_response.status_code == 200, map_response.text
    feature = map_response.json()["features"][0]
    assert feature["geometry"]["coordinates"] == [74.85, 12.85]
    assert feature["properties"]["coordinate_verification_status"] == "verified"
    with test_database() as session:
        device = IoTDevice(
            external_device_id="MAP-TEST-DEVICE",
            status="active",
            sample_source="demo_sample",
            station_id=UUID(station_id),
            last_seen_at=datetime.now(UTC),
        )
        session.add(device)
        session.flush()
        session.add(
            SensorReading(
                device_id=device.id,
                station_id=UUID(station_id),
                boot_id="test-boot",
                sequence=1,
                received_at=datetime.now(UTC),
                tds_adc_raw=245,
                tds_probe_voltage_mv=Decimal("344.00"),
                water_temp_c=Decimal("25.31"),
                temperature_valid=True,
                calibration_status="uncalibrated_voltage_only",
                sample_source="demo_sample",
            )
        )
        session.commit()
    map_with_telemetry = client.get("/api/v1/geospatial/stations?west=74.8&south=12.8&east=75&north=13")
    feature = map_with_telemetry.json()["features"][0]
    assert feature["properties"]["device_count"] == 1
    assert feature["properties"]["device_status"] in {"online", "stale"}
    assert feature["properties"]["latest_tds_probe_voltage_mv"] == 344.0
    assert feature["properties"]["latest_water_temp_c"] == 25.31
    assert feature["properties"]["latest_sample_source"] == "demo_sample"
    assert client.get("/api/v1/geospatial/stations?west=75&south=12&east=74&north=13").status_code == 422

    with test_database() as session:
        saved_area = session.scalar(select(StudyArea).where(StudyArea.id == UUID(area_id)))
        saved_station = session.scalar(select(MonitoringStation).where(MonitoringStation.id == UUID(station_id)))
        assert saved_area and saved_area.verification_status == "verified"
        assert saved_station and saved_station.coordinate_source == "Test-only coordinate source"
        assert saved_station.coordinate_verified_at is not None


def test_study_area_import_requires_administrator(client, monkeypatch):
    monkeypatch.setattr(settings, "admin_api_token", SecretStr(ADMIN_TOKEN))
    result = client.post(
        "/api/v1/study-areas/import",
        headers={"Authorization": "Bearer " + ADMIN_TOKEN},
        json={},
    )
    assert result.status_code == 422
