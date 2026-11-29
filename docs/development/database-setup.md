# Local PostgreSQL/PostGIS setup

## Prerequisites and local secrets

Install Docker Desktop and ensure its engine is running. Docker is not installed in the environment used to create this configuration, so no database container was started here.

From the repository root, copy `.env.example` to `.env` and replace `POSTGRES_PASSWORD=CHANGE_ME` with a locally generated password. Set the identical password in `DATABASE_URL`; URL-encode reserved characters in the URL. Do not share or commit `.env`.

## Start the database

```powershell
docker compose up -d db
docker compose ps
```

The database is published only on `127.0.0.1:5432`. It uses the named volume `aquasentinel-postgres-data`, a `pg_isready` health check, and restart policy `unless-stopped`. The ESP32 must call FastAPI; it never connects to PostgreSQL. Never run `docker compose down -v` or remove the volume as part of ordinary setup.

## Install the API and apply migrations

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r apps/api/requirements.lock -e apps/api --no-deps
python -m alembic -c apps/api/alembic.ini upgrade head
python -m alembic -c apps/api/alembic.ini current
```

The initial migration enables the PostGIS extension and creates the core schema. Check `<http://127.0.0.1:8000/ready>` while the API is running; it verifies a database connection, installed PostGIS extension, and an SRID 4326 spatial function query. `/health` checks process liveness without requiring a database.

## Migration authoring and rollback

Generate a draft after editing ORM models:

```powershell
python -m alembic -c apps/api/alembic.ini revision --autogenerate -m "describe schema change"
```

Review the generated Python migration and confirm constraints, indexes, PostGIS operations, and downgrade behavior before applying it. Autogeneration does not run migrations. A safe development rollback command is:

```powershell
python -m alembic -c apps/api/alembic.ini downgrade -1
```

Use downgrade only after confirming the affected schema/data are disposable or backed up; the initial migration downgrade drops the three core tables. Never run destructive migrations automatically.

## Stop safely

```powershell
docker compose stop db
```

This stops the database without deleting its named persistent volume. Bring it back with `docker compose start db`.
