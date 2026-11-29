from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import settings
from app.database.base import Base
from app.models import (AssessmentMethodProfile, AssessmentNarrative, AssessmentRun, CalibrationPoint, EnvironmentalDataset, EnvironmentalImport, FieldSample, GroundwaterLevel, IoTDevice, LaboratoryResult, MonitoringStation, ProcessingJob, RasterAsset, SamplingCandidate, SamplingPlan, SamplingSite, SatelliteCatalogItem, SatelliteCatalogSearch, SatelliteCatalogSearchResult, SensorCalibration, SensorReading, StudyArea, User, UserSession)  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def database_url() -> str:
    if settings.database_url is None:
        raise RuntimeError("DATABASE_URL must be configured before running Alembic")
    return settings.database_url.get_secret_value()


def run_migrations_offline() -> None:
    url = database_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_as_batch=False,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = database_url().replace("%", "%%")
    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        pool_pre_ping=True,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
