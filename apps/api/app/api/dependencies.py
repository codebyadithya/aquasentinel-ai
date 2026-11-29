from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.session import get_database_session
from app.models import IoTDevice, User
from app.security.sessions import current_session, require_csrf
from app.security.tokens import constant_time_equal, token_digest

bearer = HTTPBearer(auto_error=False)
SessionDep = Annotated[Session, Depends(get_database_session)]


def _legacy_admin(credentials: HTTPAuthorizationCredentials | None) -> bool:
    configured = settings.admin_api_token
    return bool(
        configured
        and configured.get_secret_value()
        and credentials
        and constant_time_equal(credentials.credentials, configured.get_secret_value())
    )


def require_roles(*allowed_roles: str):
    def dependency(
        request: Request,
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
        session: SessionDep,
    ) -> User | None:
        authenticated = current_session(request, session)
        if authenticated:
            user, _ = authenticated
            if user.role not in allowed_roles:
                raise HTTPException(status_code=403, detail="Insufficient permissions")
            return user
        if _legacy_admin(credentials) and "admin" in allowed_roles:
            return None
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return dependency


def require_admin(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: SessionDep,
) -> User | None:
    if _legacy_admin(credentials):
        return None
    authenticated = current_session(request, session)
    if authenticated:
        user, _ = authenticated
        if user.role != "admin":
            raise HTTPException(status_code=403, detail="Administrator role required")
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            require_csrf(request)
        return user
    configured = settings.admin_api_token
    if configured is None or not configured.get_secret_value():
        raise HTTPException(status_code=503, detail="Administrative API is not configured")
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Administrative authorization required",
        headers={"WWW-Authenticate": "Bearer"},
    )


def authenticated_device(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: SessionDep,
) -> IoTDevice:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Device authorization required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    device = session.scalar(
        select(IoTDevice).where(IoTDevice.auth_token_hash == token_digest(credentials.credentials))
    )
    if device is None or device.token_revoked_at is not None or device.status != "active":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid device credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return device
