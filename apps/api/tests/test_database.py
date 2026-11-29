from contextlib import contextmanager
from decimal import Decimal

import pytest
from sqlalchemy import DateTime
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from app.core.config import Settings
from app.database import session
from app.database.base import Base
from app.database.readiness import DatabaseNotReady, check_database_readiness
from app.models import (AssessmentMethodProfile, AssessmentNarrative, AssessmentRun, CalibrationPoint, EnvironmentalDataset, EnvironmentalImport, FieldSample, GroundwaterLevel, IoTDevice, LaboratoryResult, MonitoringStation, ProcessingJob, RasterAsset, SamplingCandidate, SamplingPlan, SamplingSite, SatelliteCatalogItem, SatelliteCatalogSearch, SatelliteCatalogSearchResult, SensorCalibration, SensorReading, StudyArea, User, UserSession)
from app.services.legacy_sqlite_import import (
    LegacyReading,
    build_idempotent_reading_insert,
)


def test_database_url_requires_explicit_psycopg_driver() -> None:
    with pytest.raises(ValueError, match=r"postgresql\+psycopg"):
        Settings(_env_file=None, database_url="postgresql://user:pass@localhost/db")

    config = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://user:pass@localhost/db",
    )
    assert config.database_url is not None
    assert "pass" not in str(config.database_url)


def test_model_metadata_has_core_tables_and_constraints() -> None:
    assert set(Base.metadata.tables) == {
        "monitoring_stations",
        "iot_devices",
        "sensor_readings",
        "users",
        "user_sessions",
        "study_areas",
        "satellite_catalog_items",
        "satellite_catalog_searches",
        "satellite_catalog_search_results",
        "processing_jobs",
        "raster_assets",
        "environmental_datasets",
        "sampling_sites",
        "field_samples",
        "laboratory_results",
        "groundwater_level_observations",
        "sensor_calibrations",
        "sensor_calibration_points",
        "assessment_method_profiles",
        "assessment_runs",
        "sampling_plans",
        "sampling_candidates",
        "environmental_imports",
        "assessment_narratives",
    }
    station = MonitoringStation.__table__
    device = IoTDevice.__table__
    reading = SensorReading.__table__
    assert station.c.location.nullable is True
    assert station.c.location.type.srid == 4326
    assert any(index.name == "ix_monitoring_stations_location_gist" for index in station.indexes)
    assert device.c.station_id.nullable is True
    assert reading.c.sampled_at.nullable is True
    assert reading.c.received_at.type.timezone is True
    assert reading.c.sampled_at.type.timezone is True
    assert reading.c.tds_adc_raw.type.python_type is int
    assert reading.c.tds_probe_voltage_mv.type.precision == 8
    assert reading.c.water_temp_c.type.scale == 2
    assert "uq_sensor_readings_device_boot_sequence" in {
        constraint.name for constraint in reading.constraints
    }
    assert all(column.type.timezone for table in (station, device) for column in table.columns if isinstance(column.type, DateTime))
    area = StudyArea.__table__
    assert area.c.geometry.type.srid == 4326
    assert not area.c.geometry.nullable
    assert any(index.name == "ix_study_areas_geometry_gist" for index in area.indexes)
    product = SatelliteCatalogItem.__table__
    assert product.c.footprint.type.srid == 4326
    assert any(index.name == "ix_satellite_catalog_items_footprint_gist" for index in product.indexes)
    assert SatelliteCatalogSearch.__table__.c.user_id.nullable is False
    assert any(constraint.name == "uq_satellite_product_provider_collection_item" for constraint in product.constraints)


def test_models_compile_for_postgresql_with_named_constraints() -> None:
    dialect = postgresql.dialect()
    for model in (MonitoringStation, IoTDevice, SensorReading, StudyArea, SatelliteCatalogItem, SatelliteCatalogSearch, SatelliteCatalogSearchResult, SamplingSite, FieldSample, LaboratoryResult, GroundwaterLevel, SensorCalibration, CalibrationPoint, AssessmentMethodProfile, AssessmentRun, SamplingPlan, SamplingCandidate, EnvironmentalImport, AssessmentNarrative, ProcessingJob, RasterAsset, EnvironmentalDataset, User, UserSession):
        ddl = str(CreateTable(model.__table__).compile(dialect=dialect))
        assert f"CREATE TABLE {model.__tablename__}" in ddl
    ddl = str(CreateTable(SensorReading.__table__).compile(dialect=dialect))
    assert "CHECK (tds_adc_raw >= 0 AND tds_adc_raw <= 4095)" in ddl
    assert "uq_sensor_readings_device_boot_sequence" in ddl


def test_idempotent_import_sql_targets_named_device_boot_sequence_constraint() -> None:
    reading = LegacyReading(
        legacy_record_id=1,
        device_id="fixture-device",
        boot_id="fixture-boot",
        sequence=1,
        tds_adc_raw=100,
        tds_probe_voltage_mv=Decimal("500"),
        water_temp_c=Decimal("20"),
        temperature_valid=True,
        calibration_status="uncalibrated_voltage_only",
        received_at="2026-01-01T00:00:00Z",
    )
    sql = str(
        build_idempotent_reading_insert("00000000-0000-0000-0000-000000000001", reading, "sqlite:test")
        .compile(dialect=postgresql.dialect())
    )
    assert "ON CONFLICT ON CONSTRAINT uq_sensor_readings_device_boot_sequence DO NOTHING" in sql


def test_legacy_timestamp_is_normalized_to_utc_and_invalid_temperature_stays_flagged() -> None:
    reading = LegacyReading(
        legacy_record_id=2,
        device_id="fixture-device",
        boot_id="fixture-boot",
        sequence=2,
        tds_adc_raw=120,
        tds_probe_voltage_mv=Decimal("600"),
        water_temp_c=Decimal("200"),
        temperature_valid=False,
        calibration_status="uncalibrated_voltage_only",
        received_at="2026-01-01T02:00:00+02:00",
    )

    assert reading.received_at.isoformat() == "2026-01-01T00:00:00+00:00"
    assert reading.water_temp_c == Decimal("200")
    assert reading.temperature_valid is False


def test_temperature_marked_valid_must_be_present_and_plausible() -> None:
    with pytest.raises(ValueError, match="valid temperature"):
        LegacyReading(
            legacy_record_id=3,
            device_id="fixture-device",
            boot_id="fixture-boot",
            sequence=3,
            tds_adc_raw=120,
            tds_probe_voltage_mv=Decimal("600"),
            water_temp_c=Decimal("200"),
            temperature_valid=True,
            calibration_status="uncalibrated_voltage_only",
            received_at="2026-01-01T00:00:00Z",
        )


def test_session_dependency_closes_session(monkeypatch) -> None:
    state = {"closed": False}
    marker = object()

    @contextmanager
    def fake_session():
        try:
            yield marker
        finally:
            state["closed"] = True

    monkeypatch.setattr(session, "get_session_factory", lambda: fake_session)
    dependency = session.get_database_session()

    assert next(dependency) is marker
    dependency.close()
    assert state["closed"] is True


class FakeResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def scalar_one(self):
        return self.value


class FakeConnection:
    def __init__(self, postgis_version="3.7.0"):
        self.postgis_version = postgis_version

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def execute(self, statement, params=None):
        if params and params.get("extension") == "postgis":
            return FakeResult(self.postgis_version)
        return FakeResult(4326)


class FakeEngine:
    def __init__(self, postgis_version="3.7.0"):
        self.postgis_version = postgis_version

    def connect(self):
        return FakeConnection(self.postgis_version)


def test_readiness_runs_postgis_and_srid_queries() -> None:
    assert check_database_readiness(FakeEngine()) == "3.7.0"


def test_readiness_rejects_missing_postgis_extension() -> None:
    with pytest.raises(DatabaseNotReady, match="PostGIS extension"):
        check_database_readiness(FakeEngine(postgis_version=None))


def test_settings_without_database_url_are_allowed_for_liveness() -> None:
    config = Settings(_env_file=None, database_url=None)
    assert config.database_url is None
