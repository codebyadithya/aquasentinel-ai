# Task 09 local development and testing

Use the same `.venv` and npm workspace as Tasks 01–08. Start PostgreSQL/PostGIS using the existing Compose file. Set `.env` from `.env.example`; never copy real credentials into tracked files. Check database readiness before applying the new migration. Revision `20261124_0007` follows Task 08 revision `20261124_0006`.

```powershell
docker compose up -d db
..\.venv\Scripts\python.exe -m alembic -c apps/api/alembic.ini current
..\.venv\Scripts\python.exe -m alembic -c apps/api/alembic.ini upgrade head
..\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir apps/api --host 0.0.0.0 --port 8000
npm run dev
```

Run backend tests with `..\.venv\Scripts\python.exe -m pytest apps/api/tests -q`; frontend checks with `npm test`, `npm run typecheck`, `npm run lint`, `npm run build`, `npm run format:check`. pyproj is optional and currently absent; candidate-generation requests return a clear blocked-dependency response until available. No database, external AI provider or regional field dataset was available in the implementation environment.

For CSV lab import, download `/api/v1/field/imports/template`, preview UTF-8 CSV through `/api/v1/field/imports/preview` with `Content-Type: text/csv`, then explicitly commit the returned `import_id`. The current request-size guard limits previews to 15 KB.
