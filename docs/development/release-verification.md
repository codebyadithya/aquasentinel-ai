# Release verification

Run the deterministic, non-destructive release suite from the repository root:

```powershell
\.venv\Scripts\python.exe scripts/verify_release.py
```

The script compiles Python, runs API/worker tests, checks Python requirements, verifies a single Alembic head, then runs frontend tests, TypeScript, ESLint, production build, and formatting. Ruff and `pip-audit` run only when installed. To enable the network-backed npm production dependency audit, set `$env:AQUASENTINEL_RUN_NETWORK_AUDITS = "1"` before running it.

The Alembic-head check reads revision metadata only; it does not prove a migration applies. `test_postgis_integration.py` is skipped unless `AQUASENTINEL_TEST_DATABASE_URL` points to a disposable PostGIS database. Use a disposable database and explicitly provision its test URL before live integration tests. The release verifier never runs migrations or resets databases.
