# Authentication, user administration and dashboard APIs

Base path: `/api/v1`. The browser uses same-origin requests via the Vite `/api` proxy and HTTP-only session cookies. All examples are illustrative, not operational account data. Never put credentials in URLs or logs.

## Human sessions

### `GET /auth/csrf`

Creates a short-lived CSRF cookie and returns the same token for the immediate request flow. The web client sends it as `X-CSRF-Token` for each state-changing request; it does not persist the token in web storage.

### `POST /auth/login`

Requires a valid CSRF cookie/header pair. Request:

```json
{ "email": "operator@example.test", "password": "example-password" }
```

Returns a user summary and `must_change_password`, and sets an HTTP-only session cookie. Invalid or inactive-account credentials receive the same generic `401` response.

### `GET /auth/me`, `POST /auth/logout`, `POST /auth/password`

`/me` returns the current user, or `401` when the session is absent, revoked or expired. Logout requires CSRF validation, revokes the session and clears the cookie. Password change requires current password and a new password of at least 12 characters; it revokes prior sessions and replaces the current cookie. The forced-change flag is cleared only after a successful password change.

## User administration (admin role)

- `GET /auth/users` lists accounts without password hashes or session tokens.
- `POST /auth/users` creates a user from `{ "email", "full_name", "role" }`. A random `temporary_password` is returned once and `must_change_password` is true. The caller must share it through an approved private channel.
- `PATCH /auth/users/{user_uuid}` accepts `role` and/or `is_active`. Role changes and deactivation revoke sessions. The last active administrator and the current administrator's own access cannot be removed through their browser session.

These endpoints accept an authenticated admin browser session with CSRF protection. The temporary Task 03 admin Bearer credential remains a compatibility path. There is no public signup or multi-tenant authorization.

## Dashboard summary

### `GET /dashboard/summary?period_hours=24`

Requires any signed-in role. `period_hours` is bounded to 1–720. Returns the database-derived reading count for the selected window, latest reading time, device health counts (`online`, `stale`, `offline`, `never_connected`, `disabled`), per-device latest values and up to ten recent readings. Missing values remain null. Online/stale thresholds use `DEVICE_ONLINE_SECONDS` and `DEVICE_STALE_SECONDS`.

The dashboard's readings, devices, health and station read APIs now accept admin, operator or viewer sessions. Device/station mutations continue to require administrator authorization. Existing `ADMIN_API_TOKEN` access remains supported.

## Telemetry WebSocket

`WS /api/v1/telemetry/ws` accepts an active browser session cookie and an allowed web Origin. It does not accept credentials in the URL. The development subprotocol token is accepted only when `APP_ENV=development`. Events are post-persistence notifications from the existing bounded, in-process hub; clients must refresh REST history after reconnect because WebSocket delivery is not durable.
