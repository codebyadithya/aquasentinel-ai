from __future__ import annotations

from datetime import UTC, datetime
import secrets
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.api.dependencies import SessionDep, require_admin
from app.core.config import settings
from app.models import User, UserSession
from app.schemas.auth import (
    LoginIn,
    LoginOut,
    PasswordChangeIn,
    UserCreateIn,
    UserCreatedOut,
    UserOut,
    UserUpdateIn,
)
from app.security.passwords import hash_password, verify_password
from app.security.sessions import (
    clear_session_cookie,
    current_session,
    issue_session,
    require_csrf,
    set_session_cookie,
)

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])
AdminDep = Annotated[User | None, Depends(require_admin)]


@router.get("/csrf")
def csrf_token(response: Response) -> dict[str, str]:
    token = secrets.token_urlsafe(32)
    response.set_cookie(
        settings.csrf_cookie_name,
        token,
        max_age=settings.session_duration_hours * 3600,
        httponly=False,
        secure=settings.secure_session_cookies,
        samesite="strict",
        path="/",
    )
    return {"csrf_token": token}


@router.post("/login", response_model=LoginOut)
def login(payload: LoginIn, request: Request, response: Response, session: SessionDep) -> LoginOut:
    require_csrf(request)
    user = session.scalar(select(User).where(User.email == payload.email))
    if not verify_password(payload.password, user.password_hash if user else None) or user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Email or password is incorrect")

    token, _ = issue_session(user, session)
    user.last_login_at = datetime.now(UTC)
    session.commit()
    session.refresh(user)
    set_session_cookie(response, token)
    return LoginOut(user=UserOut.model_validate(user), must_change_password=user.must_change_password)


@router.get("/me", response_model=UserOut)
def current_user(request: Request, session: SessionDep) -> UserOut:
    authenticated = current_session(request, session)
    if not authenticated:
        raise HTTPException(status_code=401, detail="Authentication required")
    return UserOut.model_validate(authenticated[0])


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, session: SessionDep) -> None:
    require_csrf(request)
    authenticated = current_session(request, session)
    if authenticated:
        authenticated[1].revoked_at = datetime.now(UTC)
        session.commit()
    clear_session_cookie(response)
    return None


@router.post("/password", response_model=LoginOut)
def change_password(
    payload: PasswordChangeIn,
    request: Request,
    response: Response,
    session: SessionDep,
) -> LoginOut:
    require_csrf(request)
    authenticated = current_session(request, session)
    if not authenticated:
        raise HTTPException(status_code=401, detail="Authentication required")
    user, current = authenticated
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if payload.current_password == payload.new_password:
        raise HTTPException(status_code=422, detail="Choose a different password")

    user.password_hash = hash_password(payload.new_password)
    user.must_change_password = False
    now = datetime.now(UTC)
    session.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    token, _ = issue_session(user, session)
    session.commit()
    session.refresh(user)
    set_session_cookie(response, token)
    return LoginOut(user=UserOut.model_validate(user), must_change_password=False)


@router.get("/users", response_model=list[UserOut])
def list_users(session: SessionDep, _: AdminDep) -> list[UserOut]:
    users = session.scalars(select(User).order_by(User.email)).all()
    return [UserOut.model_validate(user) for user in users]


@router.post("/users", response_model=UserCreatedOut, status_code=201)
def create_user(payload: UserCreateIn, session: SessionDep, _: AdminDep) -> UserCreatedOut:
    temporary_password = secrets.token_urlsafe(24)
    user = User(
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(temporary_password),
        role=payload.role,
        is_active=True,
        must_change_password=True,
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status_code=409, detail="A user with this email already exists") from exc
    session.refresh(user)
    return UserCreatedOut(**UserOut.model_validate(user).model_dump(), temporary_password=temporary_password)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: UUID,
    payload: UserUpdateIn,
    session: SessionDep,
    administrator: AdminDep,
) -> UserOut:
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    values = payload.model_dump(exclude_unset=True)
    if not values:
        return UserOut.model_validate(user)
    if administrator and administrator.id == user.id and (
        values.get("is_active") is False or values.get("role", user.role) != "admin"
    ):
        raise HTTPException(status_code=409, detail="You cannot remove your own administrator access")
    if user.role == "admin" and user.is_active and (
        values.get("is_active") is False or values.get("role", user.role) != "admin"
    ):
        active_admins = session.scalar(
            select(func.count()).select_from(User).where(User.is_active.is_(True), User.role == "admin")
        )
        if active_admins == 1:
            raise HTTPException(status_code=409, detail="At least one active administrator must remain")
    for key, value in values.items():
        setattr(user, key, value)
    session.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
    session.commit()
    session.refresh(user)
    return UserOut.model_validate(user)
