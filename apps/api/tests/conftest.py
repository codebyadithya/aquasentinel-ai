from __future__ import annotations

import sys
from collections.abc import Generator
from pathlib import Path

import pytest
import json
from shapely import from_wkb, from_wkt, set_srid, to_geojson, to_wkb
from shapely.geometry import box
from fastapi.testclient import TestClient
from sqlalchemy import MetaData, create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database.base import Base
from app.database.session import get_database_session
from app.main import app as fastapi_app
import app.models as _models  # noqa: F401


@pytest.fixture
def test_database():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def install_geometry_test_stubs(connection, _record):
        def parse_geometry(value):
            if isinstance(value, bytes):
                return from_wkb(value)
            if isinstance(value, str) and value.startswith("01") and len(value) > 40:
                return from_wkb(bytes.fromhex(value))
            return from_wkt(value.split(";", 1)[1] if value.startswith("SRID=") else value)

        connection.create_function("RecoverGeometryColumn", 5, lambda *args: 1)
        connection.create_function("CreateSpatialIndex", 2, lambda *args: 1)
        connection.create_function("DiscardGeometryColumn", 2, lambda *args: 1)
        connection.create_function("ST_X", 1, lambda value: parse_geometry(value).x if value is not None else None)
        connection.create_function("ST_Y", 1, lambda value: parse_geometry(value).y if value is not None else None)
        connection.create_function("ST_AsGeoJSON", 1, lambda value: to_geojson(parse_geometry(value)))
        connection.create_function("AsGeoJSON", 1, lambda value: to_geojson(parse_geometry(value)))
        connection.create_function(
            "ST_MakeEnvelope",
            5,
            lambda west, south, east, north, _srid: json.dumps([west, south, east, north]),
        )
        connection.create_function(
            "ST_Intersects",
            2,
            lambda geometry, bounds: int(
                parse_geometry(geometry).intersects(box(*json.loads(bounds)))
            ),
        )
        connection.create_function(
            "Intersects",
            2,
            lambda geometry, bounds: int(
                parse_geometry(geometry).intersects(box(*json.loads(bounds)))
            ),
        )
        connection.create_function(
            "MakeEnvelope",
            5,
            lambda west, south, east, north, _srid: json.dumps([west, south, east, north]),
        )
        connection.create_function("GeomFromEWKT", 1, lambda value: value)
        connection.create_function("GeomFromEWKB", 1, lambda value: value)
        connection.create_function(
            "AsEWKB",
            1,
            lambda value: to_wkb(set_srid(parse_geometry(value), 4326), hex=True, include_srid=True) if value is not None else None,
        )
        connection.create_function(
            "ST_AsEWKB",
            1,
            lambda value: to_wkb(set_srid(parse_geometry(value), 4326), hex=True, include_srid=True) if value is not None else None,
        )

    metadata = MetaData()
    for table in Base.metadata.sorted_tables:
        cloned = table.to_metadata(metadata)
        for index in list(cloned.indexes):
            if index.dialect_options["postgresql"].get("using") == "gist":
                cloned.indexes.remove(index)
    metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    yield factory
    engine.dispose()


@pytest.fixture
def client(test_database) -> Generator[TestClient, None, None]:
    def override_session():
        with test_database() as session:
            yield session

    fastapi_app.dependency_overrides[get_database_session] = override_session
    with TestClient(fastapi_app) as test_client:
        yield test_client
    fastapi_app.dependency_overrides.clear()
