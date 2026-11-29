# Security, reliability and repository hygiene audit

## Positive controls found

- Human passwords use Argon2 (`apps/api/app/security/passwords.py`). Browser sessions are opaque, persist only a SHA-256 token digest, have expiry/revocation and use HTTP-only cookies (`security/sessions.py`, `models/user.py`). Cookie `Secure` activates in production; CSRF token and configured Origin checks protect mutations.
- Human sessions, role checks, device tokens and legacy `ADMIN_API_TOKEN` are separate. Device tokens are generated with `secrets`, hashed with SHA-256 and compared in constant time (`security/tokens.py`, `api/dependencies.py`). Token endpoints return plaintext only on provision/rotation.
- FastAPI role dependencies gate backend routes; viewer/operator/admin are not only UI-hidden controls. WebSocket uses a human session cookie and Origin validation; development token is limited to development.
- PostgreSQL URL is `SecretStr` and explicitly requires `postgresql+psycopg`; CDSE URLs are HTTPS/host-allowlisted. External redirects from OData are checked. Provider credentials remain server-side.
- GeoJSON and request body limits exist; storage uses opaque keys with root containment checks; CDSE downloads stream to staging and use atomic promotion; archive extraction is safety-checked in worker code. Tile/download APIs require human authentication and validate tile coordinates.
- DB port binds loopback in `compose.yaml`; `.gitignore` excludes `.env`, local `secrets.h`, DB/runtime files and generated rasters. Docker production compose removes API/web/db port mappings and expects external TLS proxy/networking.
- Secret-pattern scan of source/config files (excluding local secret files and dependency/build trees) found no private-key, common GitHub-token, AWS access-key or OpenAI-key pattern. This is a limited pattern scan, not a full secret audit.

## Material verification gaps and risks

| Severity | Finding                                                         | Evidence / implication                                                                                                                                                                                                                                                                                          |
| -------- | --------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| P0       | No `.git` directory in this project folder.                     | Git root/status and tracked-file secret history cannot be checked. `.env` and firmware `secrets.h` are present in the filesystem, with ignore rules that appear correct, but tracked status is unknown. Do not publish until repository provenance and archive exclusions are confirmed in a real Git checkout. |
| P0       | No live DB/Docker.                                              | `scripts/preflight.py` reports PostGIS unavailable; Docker daemon pipe is absent. No live migration, auth, API-to-DB, backup/restore, worker lease or spatial query assurance.                                                                                                                                  |
| P1       | No login rate limiter/account lockout is evident in auth route. | Password verifier is sound, but exposed login brute-force resistance is not demonstrated. Keep service local for demo; do not expose publicly.                                                                                                                                                                  |
| P1       | No general API rate limiting is evident.                        | Request size, bounded list limits and provider timeouts exist, but request-frequency/resource controls are not comprehensive.                                                                                                                                                                                   |
| P1       | Production readiness is not certification.                      | `compose.production.yaml` removes published ports and marks secure cookies, but relies on external TLS/reverse proxy, network, secret injection, observability and backup operations. No deployment rehearsal.                                                                                                  |
| P1       | Worker/system status cannot prove idle worker health.           | `/api/v1/system/status` explicitly reports `idle_or_unverified` if no active job heartbeat; there is no separate worker heartbeat.                                                                                                                                                                              |
| P1       | Raster serving depends on optional API-side Rasterio.           | The active env lacks Rasterio; API returns 503 for tile request. Private download path auth exists; actual successful tile render is not confirmed.                                                                                                                                                             |
| P2       | Logging/audit visibility is partial.                            | Worker uses job-scoped logs and sanitized error response, but no centralized log/alerting service or production incident process is configured.                                                                                                                                                                 |

## Environment and dependency integrity

This review is an engineering audit informed by applicable OWASP ASVS 5.0.0 Level 1 topics; it is not a formal ASVS assessment or certification.

`python` resolves to `C:\Users\Adith\Documents\AquaSentinel_IoT_Backend\aquasentinel-ai\.venv\Scripts\python.exe`, not an AquaSentinel workspace-local `.venv`; `sys.path` includes that sibling repository. This explains why API tests can import packages while preflight still reports some optional modules missing. `pip check` passes in that interpreter, but it is not proof that this repository's lock install is correct. `pyproj`, Rasterio, and Ruff are absent there. Docker CLI version is 29.9.3 but the daemon is unavailable.

## Files to exclude from any public submission

- `.env`, all non-example `.env.*`, firmware `**/secrets.h`.
- Database/SQLite/dump/backup files, Docker volumes, private `var/` storage, uploaded field records, satellite archives, generated rasters, logs, caches, `.venv`, `node_modules`, build output, and prior ZIPs.
- The packaging script `scripts/package_release.py` excludes these classes and checks expected files/archives, but it was not run in this audit because the audit requested no packaging/source mutation.

Do not print, copy, rotate or modify local credentials as part of the audit. Do not expose the `ADMIN_API_TOKEN`, device tokens, session cookies, CDSE credentials, OpenAI key, Wi-Fi settings, or database URL.
