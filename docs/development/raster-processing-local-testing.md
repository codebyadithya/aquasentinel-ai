# Raster processing local setup and testing

## Services and optional tools

1. Copy `.env.example` to ignored `.env`, set the local Postgres `DATABASE_URL` and `POSTGRES_PASSWORD`, and leave CDSE credentials unset until explicitly authorized. The API and public catalogue discovery work without CDSE download credentials.
2. Start PostGIS and apply the reviewed migration explicitly:

   ```powershell
   docker compose up -d db
   cd apps/api
   ..\..\.venv\Scripts\python.exe -m alembic upgrade head
   cd ..\..
   ```

3. Start API in one terminal:

   ```powershell
   $env:PYTHONPATH = "apps/api"
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
   ```

4. Start frontend: `npm run dev -- --host 127.0.0.1` (http://127.0.0.1:5173).
5. Install the worker API package in the shared environment (`pip install -e apps/api`) and optional raster extra (`pip install -e "apps/worker[raster]"`). The extra pins Rasterio; the worker's base dependencies pin NumPy and pyproj. Rasterio's wheel carries GDAL on supported platforms. Confirm both the GTiff reader and COG writer drivers before running raster jobs. Compose installs this same extra in its worker image.
6. Configure CDSE credentials only in ignored `.env` for product downloads. The worker uses the documented CDSE password grant and keeps access/refresh tokens in process memory only; on expiry it refreshes and falls back to credential re-authentication when needed. Credentials/tokens are never returned to the browser. Start exactly one worker with `PYTHONPATH=apps/api;apps/worker` and `python -m worker.runner`. Configure `SNAP_GPT_PATH` and verify `SNAP_DEM_NAME` exists in the installed SNAP for Sentinel-1; no installer is downloaded automatically.

## Operational checks

- Check `GET /health` and `/ready`, then `GET /api/v1/indicators` with an authenticated browser session.
- Inspect Alembic head with `python -m alembic current` in `apps/api`. Do not use `create_all`, database reset, or volume removal.
- Run isolated calculations and archive-safety checks: `$env:PYTHONPATH='apps/api;apps/worker'; .\.venv\Scripts\python.exe -m pytest apps\api\tests -q`.
- Run web checks: `npm run typecheck`, `npm run lint`, `npm run build`, `npm run format:check`.
- Optional live CDSE download requires a selected actual product, exact OData identity resolution, credentials, available storage and explicit user submission. There is no demo fallback.
- CHIRPS month retrieval is explicit and public; use the Analysis page to queue one published year/month. The worker checks NumPy, Rasterio and the GDAL GTiff driver, validates the full source grid and a bounded pixel sample, then persists the source raster and metadata privately. Dataset metadata/download are served by the API; map tiles additionally require the API raster extra.
- Build the production worker using `docker compose build worker`. To run the worker-specific raster tests without adding test packages to the runtime image, build and run `docker build --target test -f apps/worker/Dockerfile -t aquasentinel-worker-test .` and `docker run --rm --network none aquasentinel-worker-test`.
- Copernicus DEM is currently ingested through the administrator provenance-validated GeoTIFF import, not an automated source downloader.

The application can start without Rasterio, SNAP, CDSE credentials or a selected AOI. Jobs are marked blocked when the required optional dependencies/credentials are missing. No live PostgreSQL, raster, provider download or browser test is implied by a unit-test pass.
