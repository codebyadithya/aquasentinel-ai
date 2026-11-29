# Platform data flows

## IoT

ESP32 → authenticated HTTPS/HTTP API on the local network → schema and range validation → PostgreSQL idempotency key `(device, boot, sequence)` → post-commit bounded in-process event hub → authenticated browser WebSocket. REST history is the recovery source after reconnect. Events are not durable or a multi-replica message bus.

## Satellite discovery and processing

Browser → authenticated API → official CDSE STAC metadata/search → saved catalogue products and search provenance → explicit user job submission with AOI snapshot → PostgreSQL job claim/lease → worker download and validation → processing outputs and provenance → private raster storage plus `raster_assets` metadata → authenticated tile/download APIs. Discovery does not imply a product was downloaded or processed.

## Field evidence and environmental intelligence

Sourced site → field sample → laboratory results/water-level observation → quality and readiness checks → approved methodology review → assessment record, when eligible → separately versioned sampling plan. Missing sources remain missing; candidates are survey proposals and require field verification.

Optional AI receives a bounded structured evidence snapshot and writes a separate narrative. It cannot edit deterministic measurements, factors, weights, or candidate coordinates.
