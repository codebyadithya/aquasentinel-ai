from __future__ import annotations

import asyncio
import hmac
from datetime import UTC, datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import SessionDep
from app.core.config import settings
from app.models import User, UserSession
from app.security.sessions import digest_session_token
from app.services.telemetry import telemetry_hub

router = APIRouter(tags=["telemetry"])
SUBPROTOCOL = "aquasentinel.telemetry.v1"
AUTH_PREFIX = "aquasentinel.auth."


def _valid_browser_session(websocket: WebSocket, session: Session) -> bool:
    token = websocket.cookies.get(settings.session_cookie_name)
    if not token:
        return False
    now = datetime.now(UTC)
    record = session.scalar(
        select(UserSession).where(
            UserSession.token_hash == digest_session_token(token),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
    )
    user = session.get(User, record.user_id) if record else None
    return bool(user and user.is_active)


def _valid_development_credential(websocket: WebSocket) -> bool:
    configured = settings.telemetry_ws_dev_token
    if settings.app_env.lower() != "development" or configured is None:
        return False
    expected = configured.get_secret_value()
    offered = websocket.scope.get("subprotocols", [])
    supplied = next((item[len(AUTH_PREFIX):] for item in offered if item.startswith(AUTH_PREFIX)), "")
    return bool(supplied and hmac.compare_digest(supplied.encode(), expected.encode()))


@router.websocket("/api/v1/telemetry/ws")
async def telemetry_websocket(websocket: WebSocket, session: SessionDep) -> None:
    origin = websocket.headers.get("origin")
    if origin is not None and origin.rstrip("/") != settings.web_origin.rstrip("/"):
        await websocket.close(code=4403)
        return
    browser_authenticated = _valid_browser_session(websocket, session)
    if not (browser_authenticated or _valid_development_credential(websocket)):
        await websocket.close(code=4401 if websocket.cookies.get(settings.session_cookie_name) else 4403)
        return

    offered = websocket.scope.get("subprotocols", [])
    await websocket.accept(subprotocol=SUBPROTOCOL if SUBPROTOCOL in offered else None)
    subscriber = telemetry_hub.subscribe()
    try:
        while True:
            try:
                event = await asyncio.wait_for(subscriber.queue.get(), timeout=25)
                if browser_authenticated and not _valid_browser_session(websocket, session):
                    await websocket.close(code=4401)
                    return
                await websocket.send_json(event)
            except TimeoutError:
                if browser_authenticated and not _valid_browser_session(websocket, session):
                    await websocket.close(code=4401)
                    return
                await websocket.send_json({"type": "heartbeat"})
    except WebSocketDisconnect:
        pass
    finally:
        telemetry_hub.unsubscribe(subscriber)
