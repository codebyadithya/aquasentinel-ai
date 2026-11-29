from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url

from app.core.config import settings


class DatabaseConfigurationError(RuntimeError):
    """Raised when no usable database URL is configured."""


def configured_database_url() -> URL:
    configured = settings.database_url
    if configured is None:
        raise DatabaseConfigurationError("DATABASE_URL is not configured")
    return make_url(configured.get_secret_value())


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    return create_engine(configured_database_url(), pool_pre_ping=True)


def dispose_engine() -> None:
    if get_engine.cache_info().currsize:
        get_engine().dispose()
        get_engine.cache_clear()
