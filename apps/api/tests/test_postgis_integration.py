import os

import pytest
from sqlalchemy import create_engine, text

from app.database.readiness import check_database_readiness

DATABASE_URL = os.getenv("AQUASENTINEL_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not DATABASE_URL,
    reason="Set AQUASENTINEL_TEST_DATABASE_URL to a disposable PostGIS test database",
)


def test_real_postgis_extension_and_spatial_query() -> None:
    assert DATABASE_URL is not None
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)
    try:
        version = check_database_readiness(engine)
        with engine.connect() as connection:
            assert connection.execute(
                text("SELECT ST_SRID(ST_SetSRID(ST_MakePoint(0, 0), 4326))")
            ).scalar_one() == 4326
        assert version
    finally:
        engine.dispose()
