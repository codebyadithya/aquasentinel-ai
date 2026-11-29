# Local deployment (Windows PowerShell)

## Prerequisites and environment

Install Python 3.12 or 3.13, Node.js 22.12+ with npm 10.9+, and Docker Desktop with Compose. From the repository root:

```powershell
Copy-Item .env.example .env
```

Edit `.env` locally. Replace both database placeholder passwords and URL-encode any reserved characters in URLs. Set `DATABASE_URL` to `127.0.0.1` for a host-run API and `DATABASE_URL_CONTAINER` to host `db` for the Compose API/worker. Do not commit `.env`.

## Compose startup (containerized API, worker and web)

```powershell
docker compose up -d db
docker compose run --build --rm --no-deps api python -m alembic -c apps/api/alembic.ini upgrade head
docker compose up -d --build
docker compose exec api python -m app.cli.create_admin
```

Open `http://127.0.0.1:5173`. Check `/health`, `/ready`, `/docs`; administrator-only integration diagnostics are `/api/v1/system/status`. Compose does not automatically apply migrations. The API health check is liveness; readiness checks PostgreSQL/PostGIS.

For ESP32 access on a trusted private hotspot, set `API_BIND_ADDRESS=0.0.0.0` in local `.env` and use the laptop's current Wi-Fi IPv4 address in ignored firmware `secrets.h`. Restrict the Windows network profile/firewall rule to the trusted private network; do not disable the firewall or expose the API publicly.

## Host-run development

Install the pinned API set and editable package, then start each service in separate PowerShell windows:

```powershell
py -3.13 -m venv .venv
\.venv\Scripts\python.exe -m pip install -r apps/api/requirements.lock
\.venv\Scripts\python.exe -m pip install --no-deps -e apps/api
\.venv\Scripts\python.exe -m alembic -c apps/api/alembic.ini upgrade head
$env:PYTHONPATH = "apps/api"
\.venv\Scripts\python.exe -m app.cli.create_admin
\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

For the worker, install the worker package and its `raster` extra after the API, then set `$env:PYTHONPATH = "apps/api;apps/worker"` and run `\.venv\Scripts\python.exe -m worker.runner`. SNAP remains separately installed. Start the UI with `npm ci` and `npm run dev` from the repository root. Use one web server on port 5173 at a time.

Run `\.venv\Scripts\python.exe scripts/preflight.py` before setup and `\.venv\Scripts\python.exe scripts/verify_release.py` for non-destructive local checks. Stop containers with `docker compose stop` or `docker compose down`; never add `-v` unless you intentionally want to remove persistent volumes after a separate backup/review.
