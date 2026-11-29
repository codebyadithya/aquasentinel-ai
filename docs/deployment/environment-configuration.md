# Environment configuration

`.env.example` lists supported settings and placeholders. Copy it to ignored `.env` and change local passwords before Compose use. The host-run API uses `DATABASE_URL` with `127.0.0.1`; containers use `DATABASE_URL_CONTAINER` with Compose host `db`. Keep the two URLs consistent in database/user/password/name.

`API_BIND_ADDRESS` and `WEB_BIND_ADDRESS` default to loopback for local safety. For ESP32 hotspot testing, API binding may be set to `0.0.0.0` on a trusted private network only. `AQUASENTINEL_STORAGE_ROOT` is private and persistent in Compose. Do not mount it into the public web root.

CDSE product-download username/password and OpenAI key are optional and server-only. Public catalogue discovery does not require download credentials. SNAP GPT and raster libraries are optional processing dependencies. `AI_PROVIDER=none` is the safe default. Never place credentials in `VITE_*` settings, URLs, logs, source code, firmware examples, or the ZIP.
