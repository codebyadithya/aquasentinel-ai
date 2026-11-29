from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

password_hasher = PasswordHasher(time_cost=3, memory_cost=65_536, parallelism=2)
_dummy_hash = password_hasher.hash("invalid-login-timing-equalization")


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, encoded: str | None) -> bool:
    if encoded is None:
        try:
            password_hasher.verify(_dummy_hash, password)
        except VerifyMismatchError:
            pass
        return False
    try:
        return password_hasher.verify(encoded, password)
    except (VerifyMismatchError, InvalidHashError):
        return False
