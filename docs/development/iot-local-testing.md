# Local IoT development and test procedure (Windows)

## Start the services

Create `.env` from `.env.example` if needed. Set `POSTGRES_PASSWORD`, matching `DATABASE_URL`, a strong `ADMIN_API_TOKEN`, and an optional `TELEMETRY_WS_DEV_TOKEN`. Do not commit `.env`.

```powershell
docker compose up -d db
python -m alembic -c apps/api/alembic.ini upgrade head
python -m uvicorn app.main:app --app-dir apps/api --host 0.0.0.0 --port 8000
```

Run the frontend separately using `npm run dev`.

- Frontend: <http://127.0.0.1:5173>
- Backend local: <http://127.0.0.1:8000>
- Health: <http://127.0.0.1:8000/health>
- Readiness (requires the migrated PostGIS DB): <http://127.0.0.1:8000/ready>
- API docs: <http://127.0.0.1:8000/docs>

## ESP32 on hotspot Wi-Fi

Connect the laptop and ESP32 to the same 2.4 GHz HONOR 90 Lite hotspot. Run `ipconfig` and use the current IPv4 address of the active Wi-Fi adapter in ignored `secrets.h`:

```cpp
#define AQUA_API_BASE_URL "http://<current-laptop-wifi-ipv4>:8000"
```

The backend binds `0.0.0.0:8000` so it can accept LAN requests. PostgreSQL remains bound to `127.0.0.1:5432`, and the ESP32 never accesses the database directly. Do not disable Windows Firewall or expose the development server publicly.

Historical DHCP values only: ESP32 `10.84.209.117`, laptop `10.84.209.99`, gateway `10.84.209.69`, SSID `AquaTest24`. The hotspot health URL `http://10.84.209.99:8000/health` and readings URL `http://10.84.209.99:8000/api/v1/readings?limit=10` are last-known examples, not current addresses. Re-run `ipconfig` before each device test.

## Provision and send a reading

Provision with the admin API command in `docs/hardware/esp32-firmware-setup.md`; provisioned device tokens are returned once only. Put that token in local ignored `secrets.h`, upload the repository sketch, and inspect serial output for HTTP status codes. A successful first POST returns `201`; an identical retry returns `200` with `duplicate: true`. Use admin authorization to inspect `GET /api/v1/readings?device_id=AQUASENTINEL_ESP32_01&limit=10` and `/api/v1/devices/AQUASENTINEL_ESP32_01/health`.

The current ESP32 remains `demo_sample` and has no station assignment. Do not attach a fabricated location. Sensor voltage is reported in millivolts and is uncalibrated.

## Shutdown and limitations

Stop Uvicorn and Vite with Ctrl+C. Stop only the local database container with `docker compose stop db`; retain its named volume. Firmware retry buffering is RAM-only and bounded to four measurements; power loss clears it. Task 03 tests use isolated SQLite and stubbed geometry operations unless a dedicated PostGIS integration test is run against a real service. Confirm `/ready` and the actual board before claiming end-to-end hardware/database verification.
