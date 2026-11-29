from __future__ import annotations

from datetime import UTC, datetime, timedelta
import hashlib
import secrets

from fastapi import HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import User, UserSession

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def digest_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def csrf_cookie_token(request: Request) -> str | None:
    return request.cookies.get(settings.csrf_cookie_name)


def require_csrf(request: Request) -> None:
    cookie = csrf_cookie_token(request)
    supplied = request.headers.get("x-csrf-token")
    origin = request.headers.get("origin")
    if origin is not None and origin.rstrip("/") != settings.web_origin.rstrip("/"):
        raise HTTPException(status_code=403, detail="Request origin is not allowed")
    if not cookie or not supplied or not secrets.compare_digest(cookie, supplied):
        raise HTTPException(status_code=403, detail="CSRF validation failed")


def current_session(request: Request, session: Session) -> tuple[User, UserSession] | None:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return None
    now = datetime.now(UTC)
    record = session.scalar(
        select(UserSession)
        .where(
            UserSession.token_hash == digest_session_token(token),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > now,
        )
    )
    if record is None:
        return None
    user = session.get(User, record.user_id)
    if user is None or not user.is_active:
        return None
    return user, record


def issue_session(user: User, session: Session) -> tuple[str, UserSession]:
    token = secrets.token_urlsafe(48)
    now = datetime.now(UTC)
    record = UserSession(
        user_id=user.id,
        token_hash=digest_session_token(token),
        created_at=now,
        expires_at=now + timedelta(hours=settings.session_duration_hours),
    )
    session.add(record)
    return token, record


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=settings.session_duration_hours * 3600,
        httponly=True,
        secure=settings.secure_session_cookies,
        samesite="strict",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        settings.session_cookie_name,
        httponly=True,
        secure=settings.secure_session_cookies,
        samesite="strict",
        path="/",
    )
