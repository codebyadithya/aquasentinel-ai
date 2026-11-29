# Satellite discovery local testing

## Configuration and start-up

Copy the safe `.env.example` to ignored `.env`. Set `DATABASE_URL` to the local PostGIS database and configure `COPERNICUS_STAC_BASE_URL` only to the approved CDSE `/v1/` endpoint. No OAuth credentials are required for public metadata discovery. Start services and migrate explicitly:

```powershell
docker compose up -d db
python -m alembic -c apps/api/alembic.ini current
python -m alembic -c apps/api/alembic.ini upgrade head
python -m uvicorn app.main:app --app-dir apps/api --host 0.0.0.0 --port 8000
npm run dev --workspace @aquasentinel/web
```

Create/login with the Task 05 administrator workflow, then visit `http://127.0.0.1:5173/app/satellite-data`. The page must show no fabricated catalogue products. With no active study-area boundary, choose the current map viewport or provide a temporary WGS 84 polygon before searching.

## Live provider diagnostic

Check the public landing page, Sentinel-1 GRD/Sentinel-2 L2A availability and queryables without executing a spatial search:

```powershell
python -m app.cli.check_copernicus
```

To run a bounded live search, provide a temporary viewport bbox explicitly. Example command syntax only; the coordinates must come from a chosen user viewport or documented test extent, not be treated as a verified AOI:

```powershell
python -m app.cli.check_copernicus --bbox WEST,SOUTH,EAST,NORTH --days 7
```

The command reports collection/queryable metadata and at most one item summary; it does not download assets. No bbox is silently assumed.

## Tests

```powershell
.venv\Scripts\python.exe -m pytest apps/api/tests -q
.venv\Scripts\python.exe -m compileall -q apps/api/app apps/api/migrations
.venv\Scripts\python.exe -m pip check
.venv\Scripts\alembic.exe -c apps/api/alembic.ini heads
npm run test --workspace @aquasentinel/web
npm run typecheck --workspace @aquasentinel/web
npm run lint --workspace @aquasentinel/web
npm run build --workspace @aquasentinel/web
npm run format:check
```

Mocked provider tests do not establish live CDSE search availability. PostGIS migrations/integration need a live PostGIS database. Browser screenshots require the browser automation host. Do not substitute in-memory fixtures for real provider data in the user interface.
