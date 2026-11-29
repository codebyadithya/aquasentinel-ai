# System overview

AquaSentinel AI is planned as a modular monolith with independently executable web, API, and background-worker components. Each component has clear boundaries; separate services are introduced only when justified.

## Platform architecture

```text
React + TypeScript web client
             │ HTTP/JSON
             ▼
FastAPI application ─────── PostgreSQL + PostGIS
       │                             ▲
       │ enqueue / status            │ derived records
       ▼                             │
Background worker → geospatial processing → environmental assessment
       │                                               │
       └───────────────────────────────────────────────┘
                              ▼
                    interactive web dashboard
```

The web application owns presentation and user interaction. FastAPI owns validated API contracts and orchestration. PostgreSQL/PostGIS will persist observations, provenance, spatial entities, derived products, and assessment records. The worker handles long-running acquisition and geospatial computations. Assessment methods must expose their inputs, assumptions, and limitations.

## IoT observation flow

```text
ESP32 → phone hotspot Wi-Fi → FastAPI ingestion → database → web client
```

The ESP32 sends periodic physical sensor observations over the local network. The API will validate the device and boot identifiers, sequence, units, calibration metadata, and source before persistence. Observations are distinct from derived indicators and must retain quality context. The present Task 01 API only exposes health; ingestion is future work.

## Satellite processing flow

```text
Copernicus STAC → asynchronous product discovery/acquisition
                → raster processing → derived indicators
                → assessment engine → interactive geospatial dashboard
```

Satellite discovery and imagery processing are asynchronous jobs because catalogue queries, downloads, and raster operations can take substantially longer than an interactive API request. Preserve product identifiers, acquisition timestamps, processing timestamps, and source metadata. This is a separate flow from continuously arriving IoT observations; observations should not wait for a satellite job to complete.

Satellite surface observations do not directly measure underground groundwater salinity. Derived indicators are not automatically validated predictions. See `../methodology/scientific-limitations.md`.

## Service endpoints in local development

- React/Vite: `http://127.0.0.1:5173`
- FastAPI: bind `0.0.0.0:8000`; use `http://127.0.0.1:8000` on the laptop.
- The Vite development server proxies `/api` and `/health` to the local API.
- The ESP32 uses a device-local API base URL containing the laptop's current hotspot IPv4 address.
