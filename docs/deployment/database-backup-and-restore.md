# Database and raster backup / restore

Backups must coordinate the PostgreSQL database dump with the private raster volume. The database stores asset keys and processing lineage; restoring only one side can produce missing asset references.

With Compose running and from the repository root, stream both volumes to local files:

```powershell
\.venv\Scripts\python.exe scripts/backup.py C:\AquaSentinelBackups
```

The script writes a custom-format `pg_dump`, a compressed raster-volume archive, and SHA-256 manifest. Keep the directory on protected storage. Verify hashes and test recovery regularly. Do not commit backups.

Database restore is intentionally limited to a new database name; the script refuses unsafe identifiers and never drops or replaces the configured database:

```powershell
\.venv\Scripts\python.exe scripts/restore_database.py C:\AquaSentinelBackups\aquasentinel-db-<timestamp>.dump aquasentinel_recovery
```

Review the restored database, extension/migration state, and matching raster archive before changing configuration or routing traffic. For raster recovery, extract into a newly named/empty recovery volume or protected review directory first; compare asset keys and checksums before any controlled service switch. Do not restore over the active volume. Migration releases should include a verified pre-migration database and raster backup, a single migration operator, and a documented rollback/forward-fix decision. Never run destructive downgrade or volume removal as a recovery shortcut.
