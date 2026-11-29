# Local geospatial development and testing

## Requirements

- PostgreSQL with PostGIS (repository's postgis/postgis Compose service).
- API dependencies from apps/api/requirements.lock, including Shapely.
- Node dependencies, including MapLibre GL JS.
- A current local .env with DATABASE_URL and VITE_MAP_STYLE_URL.

Start the database without deleting its named volume, check the target database, and apply migrations:

    docker compose up -d db
    python -m alembic -c apps/api/alembic.ini current
    python -m alembic -c apps/api/alembic.ini upgrade head
    python -m uvicorn app.main:app --app-dir apps/api --host 0.0.0.0 --port 8000
    npm run dev --workspace @aquasentinel/web

The web application map is at http://127.0.0.1:5173/app/map. API docs are at http://127.0.0.1:8000/docs. The API binds to 0.0.0.0 per the IoT development arrangement; PostgreSQL remains localhost-only in Compose.

The configured map style is https://tiles.openfreemap.org/styles/liberty. A style URL is public frontend configuration, not a secret. Replace it with an appropriate provider/style and keep attribution enabled. OpenFreeMap public availability is not guaranteed.

## Spatial test levels

Run API tests:

    python -m pytest apps/api/tests -q

The ordinary suite uses SQLite and Shapely-backed geometry stubs to test request validation, API shape, coordinate ordering, filters and provenance. It does not prove PostGIS query/index behavior. The separately marked test_postgis_integration.py requires a live PostgreSQL/PostGIS URL; do not report it as passed when skipped.

Frontend checks:

    npm run test --workspace @aquasentinel/web
    npm run typecheck --workspace @aquasentinel/web
    npm run lint --workspace @aquasentinel/web
    npm run build --workspace @aquasentinel/web
    npm run format:check

If no boundary exists, the map remains usable and shows an explicit unconfigured state. Import actual sourced boundary GeoJSON through the administrator workflow; do not use a synthetic polygon in the persisted development database.
