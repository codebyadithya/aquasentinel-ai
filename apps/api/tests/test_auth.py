from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import settings
from app.models import IoTDevice, SensorReading, User, UserSession
from app.security.passwords import hash_password, verify_password
from app.security.sessions import digest_session_token

ADMIN_TOKEN = "task05-admin-token-for-tests-with-enough-entropy-123456"


def seed_admin(factory):
    with factory() as session:
        user = User(
            email="owner@example.test",
            full_name="Aqua Administrator",
            password_hash=hash_password("Initial-Aqua-Password-2026"),
            role="admin",
            is_active=True,
            must_change_password=False,
        )
        session.add(user)
        session.commit()
        return user.id


def login(client, email="OWNER@example.test", password="Initial-Aqua-Password-2026"):
    response = client.get("/api/v1/auth/csrf")
    csrf = response.json()["csrf_token"]
    return client.post(
        "/api/v1/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": email, "password": password},
    )


def csrf_headers(client):
    return {"X-CSRF-Token": client.get("/api/v1/auth/csrf").json()["csrf_token"]}


def test_argon2_password_hash_is_not_plaintext():
    encoded = hash_password("Long enough test password!")
    assert encoded.startswith("$argon2id$")
    assert encoded != "Long enough test password!"
    assert verify_password("Long enough test password!", encoded)
    assert not verify_password("incorrect", encoded)
    assert not verify_password("incorrect", None)


def test_login_generic_failures_csrf_and_session_hash(client, test_database, monkeypatch):
    monkeypatch.setattr(settings, "admin_api_token", None)
    seed_admin(test_database)
    csrf = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    missing_csrf = client.post("/api/v1/auth/login", json={"email": "owner@example.test", "password": "bad"})
    assert missing_csrf.status_code == 403
    wrong_origin = client.post(
        "/api/v1/auth/login",
        headers={"X-CSRF-Token": csrf, "Origin": "https://untrusted.example"},
        json={"email": "owner@example.test", "password": "bad"},
    )
    assert wrong_origin.status_code == 403
    absent = client.post(
        "/api/v1/auth/login", headers={"X-CSRF-Token": csrf},
        json={"email": "missing@example.test", "password": "bad"},
    )
    wrong = client.post(
        "/api/v1/auth/login", headers={"X-CSRF-Token": csrf},
        json={"email": "owner@example.test", "password": "bad"},
    )
    assert absent.status_code == wrong.status_code == 401
    assert absent.json() == wrong.json()

    response = client.post(
        "/api/v1/auth/login", headers={"X-CSRF-Token": csrf},
        json={"email": " OWNER@example.test ", "password": "Initial-Aqua-Password-2026"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["user"]["role"] == "admin"
    cookie = response.cookies.get(settings.session_cookie_name)
    assert cookie and cookie not in response.text
    assert "httponly" in response.headers["set-cookie"].lower()
    assert "samesite=strict" in response.headers["set-cookie"].lower()
    assert client.get("/api/v1/auth/me").json()["email"] == "owner@example.test"
    with test_database() as session:
        record = session.scalar(select(UserSession))
        assert record.token_hash == digest_session_token(cookie)
        assert record.token_hash != cookie


def test_logout_revokes_session_and_clears_cookie(client, test_database):
    seed_admin(test_database)
    assert login(client).status_code == 200
    response = client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    assert response.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401
    with test_database() as session:
        record = session.scalar(select(UserSession))
        assert record.revoked_at is not None


def test_roles_allow_read_only_access_and_protect_management(client, test_database, monkeypatch):
    monkeypatch.setattr(settings, "admin_api_token", SecretStr(ADMIN_TOKEN))
    seed_admin(test_database)
    assert login(client).status_code == 200
    no_csrf = client.post(
        "/api/v1/auth/users",
        json={"email": "observer@example.test", "full_name": "Read Only", "role": "viewer"},
    )
    assert no_csrf.status_code == 403
    created = client.post(
        "/api/v1/auth/users",
        headers=csrf_headers(client),
        json={"email": "observer@example.test", "full_name": "Read Only", "role": "viewer"},
    )
    assert created.status_code == 201, created.text
    assert created.json()["must_change_password"] is True
    temporary = created.json()["temporary_password"]
    assert temporary not in client.get("/api/v1/auth/users").text

    with TestClient(client.app) as viewer:
        assert login(viewer, "observer@example.test", temporary).status_code == 200
        assert viewer.get("/api/v1/devices").status_code == 200
        assert viewer.get("/api/v1/readings").status_code == 200
        denied = viewer.post("/api/v1/admin/devices", json={"device_id": "BLOCKED"})
        assert denied.status_code == 403
        assert viewer.get("/api/v1/auth/users").status_code == 403
        changed = viewer.post(
            "/api/v1/auth/password",
            headers=csrf_headers(viewer),
            json={"current_password": temporary, "new_password": "New-Secure-Password-2026"},
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["must_change_password"] is False



def test_admin_deactivation_revokes_active_sessions(client, test_database, monkeypatch):
    monkeypatch.setattr(settings, "admin_api_token", SecretStr(ADMIN_TOKEN))
    seed_admin(test_database)
    assert login(client).status_code == 200
    new_user = client.post(
        "/api/v1/auth/users", headers=csrf_headers(client),
        json={"email": "disable@example.test", "full_name": "To Disable"}
    ).json()
    user_id = new_user["id"]
    with TestClient(client.app) as other:
        assert login(other, "disable@example.test", new_user["temporary_password"]).status_code == 200
        updated = client.patch(f"/api/v1/auth/users/{user_id}", headers=csrf_headers(client), json={"is_active": False})
        assert updated.status_code == 200
        assert other.get("/api/v1/auth/me").status_code == 401
    with test_database() as session:
        records = session.scalars(select(UserSession).where(UserSession.user_id == UUID(user_id))).all()
        assert records and all(record.revoked_at is not None for record in records)


def test_expired_session_is_rejected(client, test_database):
    user_id = seed_admin(test_database)
    from app.security.sessions import issue_session

    with test_database() as session:
        user = session.get(User, user_id)
        token, record = issue_session(user, session)
        record.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        session.commit()
    client.cookies.set(settings.session_cookie_name, token)
    assert client.get("/api/v1/auth/me").status_code == 401


def test_dashboard_uses_database_records_and_distinguishes_never_connected(client, test_database):
    seed_admin(test_database)
    assert login(client).status_code == 200
    summary = client.get("/api/v1/dashboard/summary").json()
    assert summary["reading_count"] == 0
    assert summary["recent_readings"] == []
    assert summary["device_counts"]["registered"] == 0
    assert summary["latest_reading_at_utc"] is None


def test_dashboard_aggregates_real_device_health_and_readings(client, test_database, monkeypatch):
    monkeypatch.setattr(settings, "device_online_seconds", 15)
    monkeypatch.setattr(settings, "device_stale_seconds", 60)
    now = datetime.now(UTC)
    with test_database() as session:
        users = User(
            email="summary@example.test",
            full_name="Summary Admin",
            password_hash=hash_password("Summary-Admin-Password-2026"),
            role="admin",
            is_active=True,
            must_change_password=False,
        )
        session.add(users)
        devices = [
            IoTDevice(external_device_id="SUM-ONLINE", status="active", last_seen_at=now),
            IoTDevice(external_device_id="SUM-STALE", status="active", last_seen_at=now - timedelta(seconds=30)),
            IoTDevice(external_device_id="SUM-OFFLINE", status="active", last_seen_at=now - timedelta(seconds=90)),
            IoTDevice(external_device_id="SUM-NEVER", status="active"),
            IoTDevice(external_device_id="SUM-DISABLED", status="disabled"),
        ]
        session.add_all(devices)
        session.flush()
        session.add(
            SensorReading(
                device_id=devices[0].id,
                boot_id="summary-boot",
                sequence=1,
                received_at=now,
                tds_adc_raw=245,
                tds_probe_voltage_mv=344,
                water_temp_c=25,
                temperature_valid=True,
                calibration_status="uncalibrated_voltage_only",
                sample_source="demo_sample",
            )
        )
        session.commit()

    assert login(client, "summary@example.test", "Summary-Admin-Password-2026").status_code == 200
    response = client.get("/api/v1/dashboard/summary?period_hours=24")
    assert response.status_code == 200, response.text
    summary = response.json()
    assert summary["reading_count"] == 1
    assert len(summary["recent_readings"]) == 1
    assert summary["recent_readings"][0]["tds_probe_voltage_mv"] == 344.0
    assert summary["recent_readings"][0]["source"] == "demo_sample"
    assert summary["device_counts"] == {
        "registered": 5,
        "online": 1,
        "stale": 1,
        "offline": 1,
        "never_connected": 1,
        "disabled": 1,
    }
