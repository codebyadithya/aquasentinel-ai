# Application and user setup

## Start database and API

Use the existing local PostgreSQL/PostGIS Compose service and ignored `.env`. Keep `DATABASE_URL` aligned with the Postgres variables. Then apply the reviewed migration explicitly:

```powershell
docker compose up -d db
py -3.13 -m pip install -r apps/api/requirements.lock -e apps/api --no-deps
py -3.13 -m alembic -c apps/api/alembic.ini upgrade head
py -3.13 -m uvicorn app.main:app --app-dir apps/api --host 0.0.0.0 --port 8000
```

Check `http://127.0.0.1:8000/health` for liveness and `/ready` for PostgreSQL/PostGIS readiness. Do not delete the named database volume. On a local network, the API binds to `0.0.0.0` for the ESP32; PostgreSQL remains loopback-bound.

## Create the first administrator

With the database migration applied and `DATABASE_URL` available in the environment, run from the repository root after installing the API package:

```powershell
py -3.13 -m app.cli.create_admin
```

The CLI prompts for the email, full name and initial password without echoing the password. It creates no default credentials. Public registration is disabled.

## Start the web app

In a separate terminal from the repository root:

```powershell
npm install
npm run dev
```

Open `http://127.0.0.1:5173`, then sign in at `/login`. The browser sends same-origin API requests through Vite's `/api` proxy; it does not need a changing laptop IP. The first admin can create operator/viewer accounts from `/app/users`. A temporary password is presented once and the new account must replace it at first sign-in.

## Provision and monitor ESP32

From the application, use the Devices page to provision a device. Copy its one-time token into the ignored firmware `secrets.h`, then connect the ESP32 to the hotspot and point its configured API URL to the laptop's current Wi-Fi IPv4 address at port 8000. Never use a historical DHCP address without checking `ipconfig`. See `docs/hardware/esp32-firmware-setup.md` for wiring and upload steps. Readings become visible on `/app/monitor` after accepted ingestion; the server receipt timestamp remains authoritative.

## Troubleshooting

- Login returns `401`: verify the user is active and use the same normalized account email; failure text intentionally does not distinguish an unknown email.
- Login or admin writes return `403`: refresh the app page to obtain a new CSRF cookie/header pair and confirm the browser Origin matches `WEB_ORIGIN`.
- Application returns service unavailable: check API liveness and database readiness; the UI does not substitute sample data.
- WebSocket shows reconnecting: confirm the active session and `/ready`, then inspect REST history. In-process WebSocket events are bounded and not durable; reconnect causes the web client to refresh its reading snapshot.
- The demonstration ESP32 remains `demo_sample` and unassigned unless an authorized administrator assigns it to a verified station.
