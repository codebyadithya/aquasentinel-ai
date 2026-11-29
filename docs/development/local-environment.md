# Local development on Windows

## Tooling

- Node.js 26 LTS is the current LTS line; Node.js 22.12+ also satisfies the frontend engine range for this scaffold. Use npm 10 or newer.
- Python 3.12 is the baseline (3.13 is permitted by the package metadata).
- Git for Windows.
- Arduino IDE or Arduino CLI with the ESP32 board package and required OneWire/DallasTemperature libraries when compiling firmware.
- Docker Desktop with Docker Compose v2 for the local PostgreSQL/PostGIS service.

## Browser and API URLs

- Web app: <http://127.0.0.1:5173>
- API: <http://127.0.0.1:8000>
- Health: <http://127.0.0.1:8000/health>
- Readiness: <http://127.0.0.1:8000/ready> (requires PostgreSQL with PostGIS)
- API documentation: <http://127.0.0.1:8000/docs>
- PostgreSQL: `127.0.0.1:5432` (localhost only)

The Vite proxy maps frontend requests under `/api` and `/health` to `http://127.0.0.1:8000` using `VITE_API_PROXY_TARGET`. Set optional values in a developer-owned root `.env` copied from `.env.example`; never commit `.env`. This avoids changing browser API URLs with hotspot DHCP. The proxy target is for browser development; it does not change the ESP32's route to the laptop.

## Laptop and ESP32 on a phone hotspot

1. Connect both the laptop and ESP32 to the same 2.4 GHz phone hotspot.
2. On Windows, run `ipconfig` and find the IPv4 Address on the active Wi-Fi adapter. Confirm that it is the hotspot network address; do not use a stale value from this document.
3. Put that current address and port `8000` in the ignored firmware `secrets.h` as the API base URL (for example, `http://<current-laptop-wifi-ipv4>:8000`). No source edits are needed when the address changes.
4. Run FastAPI with host `0.0.0.0` and port `8000`. `0.0.0.0` is the server bind address, allowing connections on the laptop's network interfaces; clients connect to the laptop's actual IPv4 address. Keep the laptop on a trusted private hotspot network and use normal host firewall controls. Do not expose the development API publicly or disable Windows Firewall.
5. Run Vite bound to `127.0.0.1:5173`. The web UI remains local to the laptop while the API accepts local-network device traffic.

### Historical DHCP configuration

These values are the last-known successful development configuration only. They are DHCP-dependent and may change after hotspot reconnects.

| Component | Historical address |
| --------- | ------------------ |
| ESP32     | `10.84.209.117`    |
| Laptop    | `10.84.209.99`     |
| Gateway   | `10.84.209.69`     |

Hotspot: HONOR 90 Lite, SSID `AquaTest24`, 2.4 GHz. Never assume these addresses are current.

## Start and stop

From the repository root, start the frontend with `npm run dev`; stop it with Ctrl+C. Start the API in a separate terminal:

```powershell
Copy-Item .env.example .env
# Set POSTGRES_PASSWORD and DATABASE_URL in .env to the same local password.
docker compose up -d db
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r apps/api/requirements.lock -e apps/api --no-deps
alembic -c apps/api/alembic.ini upgrade head
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Stop the API with Ctrl+C. Stop the database with `docker compose stop db`; this preserves its named data volume. No existing legacy API process should be terminated to start the new service.
