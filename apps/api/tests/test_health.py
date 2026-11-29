from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api import health as health_module
from app.core.config import settings
from app.main import app
from app.database.readiness import DatabaseNotReady

client = TestClient(app)


def test_health_identifies_application_and_status() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"application": "AquaSentinel AI", "status": "healthy"}


def test_readiness_returns_503_when_database_is_unavailable(monkeypatch) -> None:
    def unavailable() -> str:
        raise DatabaseNotReady("database not configured")

    monkeypatch.setattr(health_module, "check_database_readiness", unavailable)
    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == {
        "application": "AquaSentinel AI",
        "status": "unavailable",
        "dependency": "postgresql_postgis",
    }


def test_readiness_reports_postgis_when_database_is_ready(monkeypatch) -> None:
    monkeypatch.setattr(health_module, "check_database_readiness", lambda: "3.7.0")
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {
        "application": "AquaSentinel AI",
        "status": "ready",
        "database": "postgresql",
        "postgis": "3.7.0",
    }


def test_system_status_is_admin_protected_and_reports_local_capabilities(client, monkeypatch):
    monkeypatch.setattr(settings, "admin_api_token", SecretStr("task10-status-token-long-test-value"))
    denied = client.get("/api/v1/system/status")
    assert denied.status_code == 401

    response = client.get(
        "/api/v1/system/status",
        headers={"Authorization": "Bearer task10-status-token-long-test-value"},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["api"]["status"] == "healthy"
    assert payload["worker"]["status"] == "idle_or_unverified"
    assert payload["scientific_data_counts"]["sampling_sites"] == 0
    assert payload["optional_integrations"]["copernicus_catalogue"] == "not_checked_by_status_endpoint"
