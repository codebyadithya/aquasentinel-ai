from __future__ import annotations

from datetime import UTC, datetime

from app.core.config import settings
from app.models import IoTDevice, SensorReading


def calculate_device_health(
    device: IoTDevice,
    latest: SensorReading | None = None,
    *,
    now: datetime | None = None,
) -> dict[str, object]:
    current = now or datetime.now(UTC)
    last_seen = device.last_seen_at
    if last_seen is not None and last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=UTC)
    age = max(0.0, (current - last_seen).total_seconds()) if last_seen is not None else None

    if device.status in {"disabled", "decommissioned"}:
        health = "disabled"
    elif device.status == "inactive":
        health = "inactive"
    elif age is None:
        health = "never_connected"
    elif age > settings.device_stale_seconds:
        health = "offline"
    elif age > settings.device_online_seconds:
        health = "stale"
    else:
        health = "online"

    return {
        "device_id": device.external_device_id,
        "status": health,
        "last_seen_at": last_seen,
        "seconds_since_contact": age,
        "last_ip": device.last_ip,
        "latest_sequence": latest.sequence if latest else None,
        "latest_received_at": latest.received_at if latest else None,
        "wifi_rssi_dbm": latest.wifi_rssi_dbm if latest else None,
    }
