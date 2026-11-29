import type { Map as MapLibreMap } from "maplibre-gl";

/** Keep maps created in lazy/hidden application layouts sized to their host. */
export function observeMapContainer(
  map: MapLibreMap,
  container: HTMLElement,
): () => void {
  let frame = 0;
  const resize = () => {
    if (!container.isConnected || document.visibilityState === "hidden") return;
    const { width, height } = container.getBoundingClientRect();
    if (width <= 0 || height <= 0) return;
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => map.resize());
  };
  const observer =
    typeof ResizeObserver === "undefined" ? null : new ResizeObserver(resize);
  observer?.observe(container);
  document.addEventListener("visibilitychange", resize);
  resize();

  return () => {
    cancelAnimationFrame(frame);
    observer?.disconnect();
    document.removeEventListener("visibilitychange", resize);
  };
}

type MapErrorEvent = {
  error?: { message?: string; name?: string };
  sourceId?: string;
};

/** Ignore style validation noise, but surface worker and initial-load failures. */
export function getMapFailureMessage(
  event: MapErrorEvent,
  styleLoaded: boolean,
): string | null {
  const message = event.error?.message?.trim();
  if (!message) return null;
  const workerFailure =
    /worker/i.test(event.error?.name ?? "") ||
    /worker.{0,60}(failed|error|load|start)|(?:failed|error).{0,60}worker/i.test(
      message,
    );
  if (workerFailure || !styleLoaded) {
    return "The map could not finish starting. Check the basemap connection and worker asset, then retry.";
  }
  return null;
}
