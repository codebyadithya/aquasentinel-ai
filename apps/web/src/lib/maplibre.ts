import * as maplibregl from "maplibre-gl";
import { setWorkerUrl } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";

// Resolve Vite's emitted asset against the served app URL. Keeping the worker
// same-origin avoids differences between localhost/127.0.0.1 and deployment
// hosts while retaining Vite's hashed production asset path.
const resolvedWorkerUrl = new URL(workerUrl, document.baseURI);
if (resolvedWorkerUrl.origin !== window.location.origin) {
  throw new Error(
    "MapLibre worker asset must be served from the application origin.",
  );
}

// Every map imports this module, so ESM caching registers the worker exactly
// once before any Map instance is constructed.
setWorkerUrl(resolvedWorkerUrl.href);

export { maplibregl };
