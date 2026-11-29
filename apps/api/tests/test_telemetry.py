from __future__ import annotations

import asyncio

import pytest
from pydantic import SecretStr
from starlette.websockets import WebSocketDisconnect

from app.core.config import settings
from app.services.telemetry import TelemetryHub, telemetry_hub


def test_websocket_requires_configured_development_token(client, monkeypatch):
    monkeypatch.setattr(settings, "telemetry_ws_dev_token", None)
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/telemetry/ws"):
            pass


def test_websocket_authenticates_and_cleans_up_subscriber(client, monkeypatch):
    token = "test-websocket-credential"
    monkeypatch.setattr(settings, "telemetry_ws_dev_token", SecretStr(token))
    before = telemetry_hub.subscriber_count
    offered = ["aquasentinel.telemetry.v1", f"aquasentinel.auth.{token}"]
    with client.websocket_connect("/api/v1/telemetry/ws", subprotocols=offered) as websocket:
        assert websocket.accepted_subprotocol == "aquasentinel.telemetry.v1"
        telemetry_hub.publish({"type": "sensor.reading.accepted", "sequence": 17})
        event = websocket.receive_json()
        assert event == {"type": "sensor.reading.accepted", "sequence": 17}
    assert telemetry_hub.subscriber_count == before


def test_websocket_rejects_invalid_development_token(client, monkeypatch):
    monkeypatch.setattr(settings, "telemetry_ws_dev_token", SecretStr("expected-secret"))
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            "/api/v1/telemetry/ws", subprotocols=["aquasentinel.telemetry.v1", "aquasentinel.auth.invalid"]
        ):
            pass


def test_development_websocket_credential_is_disabled_outside_development(client, monkeypatch):
    token = "test-websocket-credential-with-enough-entropy"
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "telemetry_ws_dev_token", SecretStr(token))
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect(
            "/api/v1/telemetry/ws",
            subprotocols=["aquasentinel.telemetry.v1", f"aquasentinel.auth.{token}"],
        ):
            pass


def test_websocket_accepts_an_authenticated_user_session(client, test_database, monkeypatch):
    from app.models import User
    from app.security.passwords import hash_password

    monkeypatch.setattr(settings, "telemetry_ws_dev_token", None)
    with test_database() as session:
        session.add(
            User(
                email="socket@example.test",
                full_name="Socket Operator",
                password_hash=hash_password("Websocket-Session-Password-2026"),
                role="operator",
                is_active=True,
                must_change_password=False,
            )
        )
        session.commit()
    csrf = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    logged_in = client.post(
        "/api/v1/auth/login",
        headers={"X-CSRF-Token": csrf},
        json={"email": "socket@example.test", "password": "Websocket-Session-Password-2026"},
    )
    assert logged_in.status_code == 200
    before = telemetry_hub.subscriber_count
    with client.websocket_connect("/api/v1/telemetry/ws") as websocket:
        telemetry_hub.publish({"type": "sensor.reading.accepted", "device_id": "SOCKET-TEST"})
        assert websocket.receive_json()["device_id"] == "SOCKET-TEST"
    assert telemetry_hub.subscriber_count == before


def test_bounded_telemetry_queue_drops_oldest_for_backpressure():
    async def exercise() -> None:
        hub = TelemetryHub(queue_size=2)
        subscriber = hub.subscribe()
        hub.publish({"n": 1})
        hub.publish({"n": 2})
        hub.publish({"n": 3})
        await asyncio.sleep(0)
        assert subscriber.queue.qsize() == 2
        assert subscriber.dropped_events == 1
        assert subscriber.queue.get_nowait() == {"n": 2}
        assert subscriber.queue.get_nowait() == {"n": 3}
        hub.unsubscribe(subscriber)
        assert hub.subscriber_count == 0

    asyncio.run(exercise())


def test_reading_payload_size_is_bounded(client):
    too_large = b" " * (settings.max_request_bytes + 1)
    response = client.post(
        "/api/v1/readings",
        content=too_large,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413
