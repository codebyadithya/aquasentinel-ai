FROM python:3.13.18-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /workspace
RUN apt-get update \
    && apt-get install --yes --no-install-recommends libexpat1 \
    && rm -rf /var/lib/apt/lists/*
COPY apps/api/requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir -r /tmp/requirements.lock
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY apps/api/app apps/api/app
COPY apps/api/migrations apps/api/migrations
COPY apps/api/alembic.ini apps/api/alembic.ini
COPY apps/worker/pyproject.toml apps/worker/pyproject.toml
COPY apps/worker/worker apps/worker/worker
RUN pip install --no-cache-dir --no-deps ./apps/api \
    && pip install --no-cache-dir "./apps/worker[raster]"

FROM base AS test
COPY apps/worker/tests apps/worker/tests
RUN pip install --no-cache-dir "./apps/worker[dev]"
CMD ["python", "-m", "pytest", "-q", "apps/worker/tests"]

FROM base AS runtime
RUN useradd --create-home --uid 10001 worker \
    && mkdir -p /var/aquasentinel \
    && chown -R worker:worker /var/aquasentinel
USER worker
CMD ["python", "-m", "worker.runner"]
