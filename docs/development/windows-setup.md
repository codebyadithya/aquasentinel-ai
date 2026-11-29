# Windows setup

Use PowerShell at the repository root. Install Python 3.12/3.13, Node.js 22.12+ and npm 10.9+. Docker Desktop is needed for the Compose database and container stack.

Copy `.env.example` to `.env`; configure local and container database URLs and unique local passwords. For Compose: start `db`, apply Alembic head explicitly, then start the full stack. For host-run API: create `.venv`, install `apps/api/requirements.lock`, install `apps/api` editable with `--no-deps`, migrate, bootstrap an admin, and launch Uvicorn. Start the frontend with `npm ci` then `npm run dev`. See `docs/deployment/local-deployment.md` for copyable commands.

`API_BIND_ADDRESS=0.0.0.0` is only for a trusted private network when the ESP32 needs laptop access. Find the laptop's current address with `ipconfig`; DHCP addresses are not stable. Do not disable Windows Firewall. Use `scripts/preflight.py` for read-only environment diagnostics; it does not create `.env`, install tools, change the database or probe external providers.
