from __future__ import annotations

import getpass

from sqlalchemy import select

from app.database.session import get_session_factory
from app.models import User
from app.schemas.auth import UserCreateIn
from app.security.passwords import hash_password


def main() -> None:
    email = UserCreateIn(email=input("Administrator email: "), full_name="Bootstrap Administrator").email
    full_name = input("Full name: ").strip()
    if not full_name:
        raise SystemExit("Full name is required")
    password = getpass.getpass("Initial password (12+ characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation or len(password) < 12:
        raise SystemExit("Passwords must match and contain at least 12 characters")

    with get_session_factory()() as session:
        if session.scalar(select(User.id).where(User.email == email)):
            raise SystemExit("A user with that email already exists")
        session.add(
            User(
                email=email,
                full_name=full_name,
                password_hash=hash_password(password),
                role="admin",
                is_active=True,
                must_change_password=False,
            )
        )
        session.commit()
    print("Administrator account created.")


if __name__ == "__main__":
    main()
