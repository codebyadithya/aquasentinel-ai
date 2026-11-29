# FastAPI application

Run from the repository root after installing the package and starting the local PostGIS service:

```powershell
python -m pip install -r apps/api/requirements.lock -e apps/api --no-deps
python -m uvicorn app.main:app --app-dir apps/api --host 0.0.0.0 --port 8000
```

`GET /health` reports API liveness; `GET /ready` checks PostgreSQL and PostGIS; OpenAPI is at `/docs`. Apply schema changes explicitly with `python -m alembic -c apps/api/alembic.ini upgrade head`. IoT provisioning, token handling, telemetry, station management and development WebSocket authentication are documented in `docs/api/iot-api.md`.
