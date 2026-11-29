# Human user authentication and authorization

## Boundary

Human browser sessions are separate from ESP32 device Bearer tokens and from the temporary `ADMIN_API_TOKEN`. Device provisioning, token hashing, device ingestion and idempotency remain unchanged. The single-workspace MVP does not provide organization or tenant isolation.

## Accounts and passwords

`users` stores a normalized unique email, full name, Argon2id password hash, role, activation state, mandatory password-change flag and audit timestamps. Public registration is disabled. Run `python -m app.cli.create_admin` from an environment where the API package is installed and `DATABASE_URL` is configured to create the first administrator; the CLI prompts for an initial password without echoing it. No default user or password exists.

Administrators create users through the API. A high-entropy temporary password is returned once, and the new account is required to change it before accessing other application routes. Password changes revoke active sessions and issue a replacement session to the current browser. Deactivation and role changes revoke every active session for that user.

## Session tokens and cookies

The API generates a cryptographically random opaque session token. PostgreSQL stores only its SHA-256 digest in `user_sessions`. Cookies are HTTP-only for the session, `SameSite=Strict`, and expire after the configured session duration. Cookie `Secure` is always enabled in production, regardless of a development setting. Session validity is checked against expiry, revocation and current account activation on every authenticated request. Logout revokes the server session and clears the cookie.

State-changing browser requests use a double-submit CSRF token: the API issues a random readable CSRF cookie and the web client echoes it in `X-CSRF-Token`. The API also checks the configured `WEB_ORIGIN` when an Origin header is present. Browser API calls are same-origin through the Vite `/api` proxy. Session or CSRF material is never placed in localStorage, sessionStorage or URL parameters. Authentication secrets are not logged.

## Roles

- `admin`: user administration and device/station administration, plus all read access.
- `operator`: dashboard, device, station and telemetry read access. No mutation is enabled until an operational action is explicitly granted in a later task.
- `viewer`: dashboard, device, station and telemetry read access only.

Role checks are server-side dependencies. The existing administrator Bearer credential remains a compatibility path for the Task 03 APIs and is not replaced by human sessions. Device ingestion continues to require its individual device token.

## WebSocket authentication

`/api/v1/telemetry/ws` authenticates an active, unexpired browser session cookie and validates the configured web Origin. The development subprotocol credential remains available only when `APP_ENV=development`; it is rejected outside development. Session tokens are not encoded in a WebSocket URL. The publisher remains an in-process bounded queue, not a durable stream or multi-worker broker.

## Migration and operations

Alembic revision `20261123_0003` adds `users` and `user_sessions` after Task 03 revision `20261123_0002`. Apply it explicitly with `python -m alembic -c apps/api/alembic.ini upgrade head` after the database service is ready. Never use `create_all()` or automatically downgrade a database containing user accounts or sessions.
