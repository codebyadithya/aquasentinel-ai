# Production deployment path

The repository is a release candidate, not a production-certified deployment. Production requires a reviewed host, HTTPS reverse proxy, secure secret injection, restricted database access, persistent and backed-up raster storage, monitoring, incident procedures, and a completed live migration rehearsal.

Build the Compose services and apply migrations as a separate controlled release step. For the production override, create a dedicated Docker network shared with the trusted HTTPS reverse proxy, set `AQUASENTINEL_PRODUCTION_NETWORK`, set `WEB_ORIGIN` to the exact HTTPS origin, set `APP_ENV=production`, and keep session cookies secure. Example: `docker network create aquasentinel-proxy`, then `docker compose -f compose.yaml -f compose.production.yaml up -d --build`. The override removes host port publishing; route the reverse proxy to `web:80` on that network. The web container proxies `/api` to the API internally.

Do not use the sample passwords in `.env.example`. Inject unique secrets through the deployment secret manager. Keep Postgres on the private backend network, establish database and raster backup monitoring, enforce TLS, apply rate limits at the edge, and configure trusted proxy headers before launch. Production rollout remains blocked until a clean-database migration rehearsal and restore test are completed.
