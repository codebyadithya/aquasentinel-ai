from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.database.engine import DatabaseConfigurationError, get_engine


class DatabaseNotReady(RuntimeError):
    """Database or required PostGIS functions are unavailable."""


def check_database_readiness(engine: Engine | None = None) -> str:
    try:
        active_engine = engine or get_engine()
        with active_engine.connect() as connection:
            version = connection.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = :extension"),
                {"extension": "postgis"},
            ).scalar_one_or_none()
            if version is None:
                raise DatabaseNotReady("PostGIS extension is not installed")
            spatial_srid = connection.execute(
                text("SELECT ST_SRID(ST_SetSRID(ST_MakePoint(0, 0), 4326))")
            ).scalar_one()
            if spatial_srid != 4326:
                raise DatabaseNotReady("PostGIS spatial query returned an unexpected SRID")
            return str(version)
    except (DatabaseConfigurationError, SQLAlchemyError) as exc:
        raise DatabaseNotReady("PostgreSQL/PostGIS is unavailable") from exc
