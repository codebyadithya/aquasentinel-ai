import { useMemo, useRef, useState, type FormEvent } from "react";
import {
  useMutation,
  useQueries,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  CalendarDays,
  Cloud,
  Database,
  ExternalLink,
  Layers3,
  LoaderCircle,
  RadioTower,
  Search,
  Satellite,
  ShieldAlert,
} from "lucide-react";
import { Button } from "../../components/ui/button";
import {
  api,
  ApiError,
  type SatelliteCollection,
  type SatelliteProduct,
  type SatelliteSearchRequest,
  type SatelliteSearchResult,
} from "../../services/api";
import { PageHeading, QueryError } from "../app/components";
import { formatDate } from "../app/date-format";
import { SatelliteFootprintMap } from "./satellite-footprint-map";
import "../../styles/satellite.css";

const today = new Date().toISOString().slice(0, 10);
const thirtyDaysAgo = new Date(Date.now() - 30 * 86400_000)
  .toISOString()
  .slice(0, 10);
const defaultCollections = ["sentinel-1-grd", "sentinel-2-l2a"];

function errorText(error: unknown) {
  if (error instanceof ApiError) return error.message;
  return "The catalogue request could not be completed. Check the API and provider status.";
}

function FilterField({
  name,
  label,
  collection,
  value,
  onChange,
}: {
  name: string;
  label: string;
  collection: SatelliteCollection;
  value: string;
  onChange: (value: string) => void;
}) {
  const metadata = collection.queryables?.[name];
  if (!metadata) return null;
  return (
    <label className="satellite-filter-field">
      {label}
      {Array.isArray(metadata.enum) && metadata.enum.length > 0 ? (
        <select
          value={value}
          onChange={(event) => onChange(event.target.value)}
        >
          <option value="">Any</option>
          {metadata.enum.map((option) => (
            <option key={String(option)} value={String(option)}>
              {String(option)}
            </option>
          ))}
        </select>
      ) : (
        <input
          value={value}
          onChange={(event) => onChange(event.target.value)}
          type="text"
          placeholder="Any"
        />
      )}
    </label>
  );
}

export function SatelliteDataPage() {
  const queryClient = useQueryClient();
  const uploadRef = useRef<HTMLInputElement>(null);
  const collectionsQuery = useQuery({
    queryKey: ["satellite-collections"],
    queryFn: api.satelliteCollections,
    staleTime: 15 * 60_000,
  });
  const statusQuery = useQuery({
    queryKey: ["satellite-status"],
    queryFn: api.satelliteStatus,
    staleTime: 60_000,
    retry: false,
  });
  const areasQuery = useQuery({
    queryKey: ["study-areas", "active"],
    queryFn: () => api.studyAreas(true),
    staleTime: 60_000,
  });
  const historyQuery = useQuery({
    queryKey: ["satellite-search-history"],
    queryFn: api.satelliteSearchHistory,
    staleTime: 30_000,
  });
  const [chosenCollectionIds, setChosenCollectionIds] = useState<
    string[] | null
  >(null);
  const [areaSource, setAreaSource] =
    useState<SatelliteSearchRequest["area_source"]>("viewport");
  const [studyAreaId, setStudyAreaId] = useState("");
  const [customGeoJson, setCustomGeoJson] = useState("");
  const [startDate, setStartDate] = useState(thirtyDaysAgo);
  const [endDate, setEndDate] = useState(today);
  const [resultLimit, setResultLimit] = useState(20);
  const [viewport, setViewport] = useState<number[] | null>(null);
  const [filters, setFilters] = useState<Record<string, string>>({});
  const [result, setResult] = useState<SatelliteSearchResult | null>(null);
  const [selected, setSelected] = useState<SatelliteProduct | null>(null);
  const [formError, setFormError] = useState("");

  const collections = collectionsQuery.data ?? [];
  const collectionIds =
    chosenCollectionIds ??
    collections
      .map((collection) => collection.id)
      .filter((id) => defaultCollections.includes(id));
  const selectedCollections = collections.filter((collection) =>
    collectionIds.includes(collection.id),
  );
  const collectionDetailQueries = useQueries({
    queries: selectedCollections.map((collection) => ({
      queryKey: ["satellite-collection", collection.id],
      queryFn: () => api.satelliteCollection(collection.id),
      staleTime: 15 * 60_000,
    })),
  });
  const selectedCollectionDetails = selectedCollections.map(
    (collection, index) => ({
      ...collection,
      queryables: collectionDetailQueries[index]?.data?.queryables ?? {},
    }),
  );
  const queryablesPending = collectionDetailQueries.some(
    (query) => query.isPending,
  );
  const queryablesError = collectionDetailQueries.some(
    (query) => query.isError,
  );
  const activeAreas = areasQuery.data ?? [];
  const cloudFilterSupported =
    selectedCollectionDetails.length > 0 &&
    selectedCollectionDetails.every((collection) =>
      Boolean(collection.queryables?.["eo:cloud_cover"]),
    );
  const filterQueryable: Record<string, string> = {
    instrument_mode: "sar:instrument_mode",
    orbit_direction: "sat:orbit_state",
    product_type: "product:type",
    polarization: "sar:polarizations",
    platform: "platform",
  };
  const supportsQueryable = (name: string) =>
    selectedCollectionDetails.length > 0 &&
    selectedCollectionDetails.every((collection) =>
      Boolean(collection.queryables?.[name]),
    );
  const search = useMutation({
    mutationFn: (payload: SatelliteSearchRequest) =>
      api.satelliteSearch(payload),
    onSuccess: async (value) => {
      setResult(value);
      setSelected(value.products[0] ?? null);
      await queryClient.invalidateQueries({
        queryKey: ["satellite-search-history"],
      });
    },
  });
  const pageMutation = useMutation({
    mutationFn: ({ id, page }: { id: string; page: number }) =>
      api.satelliteSearchPage(id, page),
    onSuccess: (value) => {
      setResult(value);
      const current = selected;
      setSelected(
        value.products.find((product) => product.id === current?.id) ??
          value.products.at(-1) ??
          null,
      );
      void queryClient.invalidateQueries({
        queryKey: ["satellite-search-history"],
      });
    },
  });
  const selectedMetadata = useMemo(
    () => selected?.normalized_metadata ?? {},
    [selected],
  );

  function toggleCollection(id: string) {
    setChosenCollectionIds((current) => {
      const selectedIds =
        current ??
        collections
          .map((collection) => collection.id)
          .filter((collectionId) => defaultCollections.includes(collectionId));
      return selectedIds.includes(id)
        ? selectedIds.filter((value) => value !== id)
        : [...selectedIds, id];
    });
  }

  async function loadGeoJsonFile(file?: File) {
    if (!file) return;
    if (file.size > 2 * 1024 * 1024) {
      setFormError("Temporary GeoJSON must be 2 MiB or smaller.");
      return;
    }
    setCustomGeoJson(await file.text());
    setFormError("");
    setAreaSource("temporary_geojson");
  }

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    if (!collectionIds.length) {
      setFormError("Select at least one available collection.");
      return;
    }
    if (startDate > endDate) {
      setFormError("Start date must be on or before the end date.");
      return;
    }
    const payload: SatelliteSearchRequest = {
      collection_ids: collectionIds,
      area_source: areaSource,
      start: `${startDate}T00:00:00Z`,
      end: `${endDate}T23:59:59Z`,
      limit: resultLimit,
      filters: Object.fromEntries(
        Object.entries(filters)
          .filter(
            ([key, value]) =>
              value.trim() !== "" &&
              (key === "cloud_cover_max"
                ? cloudFilterSupported
                : supportsQueryable(filterQueryable[key] ?? "")),
          )
          .map(([key, value]) => [
            key,
            key === "cloud_cover_max" ? Number(value) : value,
          ]),
      ),
    };
    if (areaSource === "active_study_area") {
      if (!activeAreas.length) {
        setFormError(
          "There is no active study-area boundary. Choose a temporary viewport or upload GeoJSON.",
        );
        return;
      }
      if (studyAreaId) payload.study_area_id = studyAreaId;
    } else if (areaSource === "viewport") {
      if (!viewport) {
        setFormError(
          "Map viewport is not ready. Wait for the map or move it, then search.",
        );
        return;
      }
      payload.bbox = viewport;
    } else {
      try {
        const geometry = JSON.parse(customGeoJson) as {
          type?: string;
          geometry?: GeoJSON.Geometry;
        };
        if (geometry.type === "Feature") payload.geometry = geometry.geometry;
        else if (geometry.type === "FeatureCollection")
          payload.geometry = customGeoJson as unknown as GeoJSON.Geometry;
        else payload.geometry = geometry as GeoJSON.Geometry;
        if (!["Polygon", "MultiPolygon"].includes(payload.geometry?.type ?? ""))
          throw new Error(
            "Upload one GeoJSON Polygon or MultiPolygon in WGS 84.",
          );
      } catch (error) {
        setFormError(
          error instanceof Error ? error.message : "GeoJSON is invalid.",
        );
        return;
      }
    }
    setResult(null);
    setSelected(null);
    search.mutate(payload);
  }

  async function loadHistory(id: string) {
    try {
      const previous = await api.satelliteSearchResult(id);
      setResult(previous);
      setSelected(previous.products[0] ?? null);
      setFormError("");
    } catch (error) {
      setFormError(errorText(error));
    }
  }

  return (
    <div className="satellite-page">
      <PageHeading
        eyebrow="Earth observation catalogue"
        title="Satellite Data Explorer"
        description="Discover and inspect real Copernicus Sentinel catalogue products. Product footprints show acquisition extent only; this workspace does not process imagery."
      />
      <div
        className={`satellite-provider-status ${statusQuery.data?.available ? "is-connected" : statusQuery.isError ? "is-unavailable" : ""}`}
        role="status"
      >
        <span className="satellite-status-dot" />
        <span>
          <strong>Copernicus Data Space</strong>
          <small>
            {statusQuery.data?.available
              ? `Catalogue reachable · STAC ${statusQuery.data.stac_version ?? "version not reported"}`
              : statusQuery.isError
                ? "Catalogue status unavailable"
                : "Checking public catalogue…"}
          </small>
        </span>
      </div>
      {statusQuery.isError && (
        <QueryError
          message="The live catalogue could not be reached. Search is disabled until provider access is restored."
          onRetry={() => void statusQuery.refetch()}
        />
      )}

      <div className="satellite-workspace">
        <aside className="satellite-controls">
          <form onSubmit={submitSearch}>
            <section className="satellite-control-section">
              <h2>
                <Satellite size={16} /> Missions & collections
              </h2>
              {collectionsQuery.isPending && (
                <p className="satellite-muted">
                  Loading live collection definitions…
                </p>
              )}
              {collectionsQuery.isError && (
                <QueryError
                  message="Collection metadata is unavailable."
                  onRetry={() => void collectionsQuery.refetch()}
                />
              )}
              {collections.map((collection) => {
                const mission = collection.id.startsWith("sentinel-1")
                  ? "Sentinel-1"
                  : "Sentinel-2";
                const checked = collectionIds.includes(collection.id);
                return (
                  <label
                    key={collection.id}
                    className={`satellite-collection ${checked ? "is-selected" : ""}`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleCollection(collection.id)}
                    />
                    <span>
                      <strong>{collection.title ?? collection.id}</strong>
                      <small>
                        {mission} · {collection.id} · live metadata
                      </small>
                      {collection.description && (
                        <small>{collection.description}</small>
                      )}
                    </span>
                  </label>
                );
              })}
              {!collectionsQuery.isPending &&
                !collectionsQuery.isError &&
                collections.length === 0 && (
                  <p className="satellite-muted">
                    No Sentinel collections were returned by the catalogue.
                  </p>
                )}
            </section>

            <section className="satellite-control-section">
              <h2>
                <Layers3 size={16} /> Search extent
              </h2>
              <label className="satellite-filter-field">
                Area source
                <select
                  value={areaSource}
                  onChange={(event) =>
                    setAreaSource(
                      event.target
                        .value as SatelliteSearchRequest["area_source"],
                    )
                  }
                >
                  <option value="viewport">Current map viewport</option>
                  <option
                    value="active_study_area"
                    disabled={!activeAreas.length}
                  >
                    Active study area
                    {activeAreas.length ? "" : " (not configured)"}
                  </option>
                  <option value="temporary_geojson">Temporary GeoJSON</option>
                </select>
              </label>
              {areaSource === "active_study_area" && (
                <>
                  <label className="satellite-filter-field">
                    Configured boundary
                    <select
                      value={studyAreaId}
                      onChange={(event) => setStudyAreaId(event.target.value)}
                    >
                      {activeAreas.map((area) => (
                        <option key={area.id} value={area.id}>
                          {area.name} · {area.verification_status}
                        </option>
                      ))}
                    </select>
                  </label>
                  {activeAreas.some(
                    (area) => area.verification_status === "provisional",
                  ) && (
                    <p className="satellite-warning">
                      <ShieldAlert size={15} /> Search extent is provisional.
                    </p>
                  )}
                </>
              )}
              {areaSource === "temporary_geojson" && (
                <>
                  <label className="satellite-filter-field">
                    Temporary WGS 84 GeoJSON
                    <textarea
                      rows={5}
                      value={customGeoJson}
                      onChange={(event) => setCustomGeoJson(event.target.value)}
                      placeholder="Paste a Polygon, MultiPolygon, Feature, or one-feature FeatureCollection"
                    />
                  </label>
                  <input
                    ref={uploadRef}
                    aria-label="Choose a GeoJSON file"
                    type="file"
                    accept=".json,.geojson,application/geo+json,application/json"
                    onChange={(event) =>
                      void loadGeoJsonFile(event.target.files?.[0])
                    }
                  />
                  <small className="satellite-muted">
                    Temporary geometry is validated for this search and is not
                    saved as a study-area boundary.
                  </small>
                </>
              )}
              <p className="satellite-note">
                No verified operational Netravati–Gurupura boundary is
                configured. Viewport center is only a navigation hint.
              </p>
            </section>

            <section className="satellite-control-section">
              <h2>
                <CalendarDays size={16} /> Acquisition interval
              </h2>
              <div className="satellite-date-grid">
                <label className="satellite-filter-field">
                  From
                  <input
                    type="date"
                    value={startDate}
                    onChange={(event) => setStartDate(event.target.value)}
                  />
                </label>
                <label className="satellite-filter-field">
                  To
                  <input
                    type="date"
                    value={endDate}
                    onChange={(event) => setEndDate(event.target.value)}
                  />
                </label>
              </div>
              <label className="satellite-filter-field">
                Results per page
                <select
                  value={resultLimit}
                  onChange={(event) =>
                    setResultLimit(Number(event.target.value))
                  }
                >
                  <option value={10}>10</option>
                  <option value={20}>20</option>
                  <option value={50}>50</option>
                </select>
              </label>
            </section>

            <section className="satellite-control-section">
              <h2>
                <Cloud size={16} /> Collection filters
              </h2>
              {queryablesPending && (
                <p className="satellite-muted">
                  Checking queryable fields for selected collections…
                </p>
              )}
              {queryablesError && (
                <QueryError
                  message="Queryable metadata could not be loaded for a selected collection."
                  onRetry={() =>
                    collectionDetailQueries.forEach(
                      (query) => void query.refetch(),
                    )
                  }
                />
              )}
              {cloudFilterSupported && (
                <label className="satellite-filter-field">
                  Maximum cloud cover (%)
                  <input
                    type="number"
                    min="0"
                    max="100"
                    step="1"
                    value={filters.cloud_cover_max ?? ""}
                    onChange={(event) =>
                      setFilters((current) => ({
                        ...current,
                        cloud_cover_max: event.target.value,
                      }))
                    }
                    placeholder="Any"
                  />
                </label>
              )}
              {selectedCollectionDetails[0] && (
                <div className="satellite-dynamic-filters">
                  <strong>Filters supported by all selected collections</strong>
                  {supportsQueryable("sar:instrument_mode") && (
                    <FilterField
                      collection={selectedCollectionDetails[0]!}
                      name="sar:instrument_mode"
                      label="Instrument mode"
                      value={filters.instrument_mode ?? ""}
                      onChange={(value) =>
                        setFilters((current) => ({
                          ...current,
                          instrument_mode: value,
                        }))
                      }
                    />
                  )}
                  {supportsQueryable("sat:orbit_state") && (
                    <FilterField
                      collection={selectedCollectionDetails[0]!}
                      name="sat:orbit_state"
                      label="Orbit direction"
                      value={filters.orbit_direction ?? ""}
                      onChange={(value) =>
                        setFilters((current) => ({
                          ...current,
                          orbit_direction: value,
                        }))
                      }
                    />
                  )}
                  {supportsQueryable("product:type") && (
                    <FilterField
                      collection={selectedCollectionDetails[0]!}
                      name="product:type"
                      label="Product type"
                      value={filters.product_type ?? ""}
                      onChange={(value) =>
                        setFilters((current) => ({
                          ...current,
                          product_type: value,
                        }))
                      }
                    />
                  )}
                  {supportsQueryable("sar:polarizations") && (
                    <FilterField
                      collection={selectedCollectionDetails[0]!}
                      name="sar:polarizations"
                      label="Exact polarization set (comma-separated)"
                      value={filters.polarization ?? ""}
                      onChange={(value) =>
                        setFilters((current) => ({
                          ...current,
                          polarization: value,
                        }))
                      }
                    />
                  )}
                  {supportsQueryable("platform") && (
                    <FilterField
                      collection={selectedCollectionDetails[0]!}
                      name="platform"
                      label="Platform"
                      value={filters.platform ?? ""}
                      onChange={(value) =>
                        setFilters((current) => ({
                          ...current,
                          platform: value,
                        }))
                      }
                    />
                  )}
                </div>
              )}
              {!cloudFilterSupported &&
                !selectedCollectionDetails.some((collection) =>
                  Object.keys(collection.queryables ?? {}).some(
                    (key) => key.startsWith("sar:") || key === "platform",
                  ),
                ) && (
                  <p className="satellite-muted">
                    No collection-specific queryables were advertised.
                  </p>
                )}
            </section>

            {formError && (
              <p className="satellite-error" role="alert">
                {formError}
              </p>
            )}
            {search.isError && (
              <p className="satellite-error" role="alert">
                {errorText(search.error)}
              </p>
            )}
            <Button
              className="satellite-search-button"
              disabled={
                search.isPending ||
                queryablesPending ||
                queryablesError ||
                !statusQuery.data?.available ||
                collectionsQuery.isError
              }
              type="submit"
            >
              <Search size={16} />{" "}
              {search.isPending ? "Searching catalogue…" : "Search products"}
            </Button>
            {search.isPending && (
              <p className="satellite-search-progress" role="status">
                <LoaderCircle size={15} /> Searching Copernicus STAC on demand…
              </p>
            )}
          </form>
        </aside>

        <main className="satellite-results-area">
          <div className="satellite-map-panel">
            <div className="satellite-panel-heading">
              <div>
                <span className="satellite-eyebrow">Catalogue footprints</span>
                <h2>Spatial results</h2>
              </div>
              <span className="satellite-result-count">
                {result
                  ? `${result.geometry_count} footprints · ${result.discovered_count} discovered`
                  : "No search yet"}
              </span>
            </div>
            <SatelliteFootprintMap
              result={result}
              selectedId={selected?.id ?? null}
              onSelect={(id) =>
                setSelected(
                  result?.products.find((product) => product.id === id) ?? null,
                )
              }
              onViewport={setViewport}
            />
            {result && (
              <p className="satellite-map-caption">
                Search extent: {result.search_area_source.replaceAll("_", " ")}
                {result.search_area_status === "provisional"
                  ? " · provisional geography"
                  : ""}
                . Footprints represent catalogue item coverage, not imagery
                values.
              </p>
            )}
          </div>

          <div className="satellite-results-panel">
            <div className="satellite-panel-heading">
              <div>
                <span className="satellite-eyebrow">Provider catalogue</span>
                <h2>Discovered products</h2>
              </div>
              {result && (
                <span className="satellite-result-count">
                  {result.discovered_count} products discovered
                </span>
              )}
            </div>
            {!result && (
              <div className="satellite-empty">
                <Database size={24} />
                <strong>Choose filters and search the catalogue</strong>
                <span>
                  Only live results returned by CDSE will appear here. No sample
                  products are inserted.
                </span>
              </div>
            )}
            {result && result.products.length === 0 && (
              <div className="satellite-empty">
                <Search size={24} />
                <strong>No products match this search</strong>
                <span>
                  Try a wider date range or adjust the spatial extent and
                  filters.
                </span>
              </div>
            )}
            {result && result.products.length > 0 && (
              <div className="satellite-table-scroll">
                <table className="satellite-table">
                  <thead>
                    <tr>
                      <th>Product</th>
                      <th>Acquired (UTC)</th>
                      <th>Collection</th>
                      <th>Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.products.map((product) => (
                      <tr
                        key={product.id}
                        className={
                          selected?.id === product.id ? "is-selected" : ""
                        }
                        onClick={() => setSelected(product)}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" || event.key === " ")
                            setSelected(product);
                        }}
                        tabIndex={0}
                      >
                        <td>
                          <strong>
                            {product.title ?? product.external_item_id}
                          </strong>
                          <small>
                            {product.platform ?? "Platform unavailable"}
                          </small>
                        </td>
                        <td>
                          {product.acquired_at
                            ? formatDate(product.acquired_at)
                            : "Unavailable"}
                        </td>
                        <td>{product.collection_id}</td>
                        <td>
                          {product.collection_id.startsWith("sentinel-2")
                            ? product.cloud_cover == null
                              ? "Cloud cover unavailable"
                              : `${product.cloud_cover}% cloud cover`
                            : `${String(product.normalized_metadata["instrument_mode"] ?? "Mode unavailable")} · ${String(product.normalized_metadata["orbit_state"] ?? "Orbit unavailable")}`}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {result?.next_page_available && (
              <div className="satellite-pagination">
                <span>
                  More results available from the provider.{" "}
                  {result.products.length} products loaded so far; total match
                  count is not reported. Catalogue metadata is not a downloaded
                  imagery archive.
                </span>
                <Button
                  variant="secondary"
                  disabled={pageMutation.isPending}
                  onClick={() =>
                    pageMutation.mutate({
                      id: result.search_id,
                      page: result.page + 1,
                    })
                  }
                >
                  {pageMutation.isPending ? "Loading…" : "Load next page"}
                </Button>
              </div>
            )}
            {pageMutation.isError && (
              <p className="satellite-error" role="alert">
                {errorText(pageMutation.error)}
              </p>
            )}
          </div>
        </main>

        <aside className="satellite-details-panel">
          <div className="satellite-panel-heading">
            <div>
              <span className="satellite-eyebrow">Selected item</span>
              <h2>Product metadata</h2>
            </div>
          </div>
          {!selected && (
            <div className="satellite-empty satellite-empty--small">
              <RadioTower size={20} />
              <span>
                Select a product row or footprint to inspect its available
                metadata.
              </span>
            </div>
          )}
          {selected && (
            <div className="satellite-product-details">
              <h3>{selected.title ?? selected.external_item_id}</h3>
              <p className="satellite-product-id">
                {selected.collection_id} / {selected.external_item_id}
              </p>
              <dl>
                <div>
                  <dt>Provider</dt>
                  <dd>{selected.provider}</dd>
                </div>
                <div>
                  <dt>Acquisition time</dt>
                  <dd>
                    {selected.acquired_at
                      ? formatDate(selected.acquired_at)
                      : "Not provided"}
                  </dd>
                </div>
                <div>
                  <dt>Platform</dt>
                  <dd>{selected.platform ?? "Not provided"}</dd>
                </div>
                <div>
                  <dt>Processing level</dt>
                  <dd>
                    {String(
                      selectedMetadata.processing_level ?? "Not provided",
                    )}
                  </dd>
                </div>
                <div>
                  <dt>Product type</dt>
                  <dd>{selected.product_type ?? "Not provided"}</dd>
                </div>
                {selected.collection_id.startsWith("sentinel-2") && (
                  <div>
                    <dt>Cloud cover</dt>
                    <dd>
                      {selected.cloud_cover == null
                        ? "Not provided"
                        : `${selected.cloud_cover}% (acquisition metadata)`}
                    </dd>
                  </div>
                )}
                {selected.collection_id.startsWith("sentinel-1") && (
                  <>
                    <div>
                      <dt>Instrument mode</dt>
                      <dd>
                        {String(
                          selectedMetadata.instrument_mode ?? "Not provided",
                        )}
                      </dd>
                    </div>
                    <div>
                      <dt>Orbit direction</dt>
                      <dd>
                        {String(selectedMetadata.orbit_state ?? "Not provided")}
                      </dd>
                    </div>
                    <div>
                      <dt>Polarization</dt>
                      <dd>
                        {Array.isArray(selectedMetadata.polarizations)
                          ? selectedMetadata.polarizations.join(", ")
                          : "Not provided"}
                      </dd>
                    </div>
                  </>
                )}
                <div>
                  <dt>Bounding box (WGS 84)</dt>
                  <dd>{selected.bbox?.join(", ") ?? "Not provided"}</dd>
                </div>
                <div>
                  <dt>Provider footprint</dt>
                  <dd>
                    {selected.geometry_status === "valid"
                      ? "Valid STAC geometry"
                      : selected.geometry_status === "invalid"
                        ? "Provider geometry is invalid"
                        : "Provider geometry unavailable"}
                  </dd>
                </div>
                <div>
                  <dt>First discovered</dt>
                  <dd>{formatDate(selected.first_discovered_at)}</dd>
                </div>
                <div>
                  <dt>Metadata refreshed</dt>
                  <dd>{formatDate(selected.last_refreshed_at)}</dd>
                </div>
              </dl>
              {selected.item_url && (
                <a
                  className="satellite-source-link"
                  href={selected.item_url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Open provider item <ExternalLink size={14} />
                </a>
              )}
              <details className="satellite-source-metadata">
                <summary>Sanitized source metadata snapshot</summary>
                <pre>{JSON.stringify(selected.source_metadata, null, 2)}</pre>
              </details>
              <p className="satellite-science-note">
                Catalogue discovery does not interpret image pixels. Sentinel
                products do not directly measure groundwater salinity or prove
                seawater intrusion.
              </p>
            </div>
          )}
        </aside>
      </div>

      <section className="satellite-history">
        <div className="satellite-panel-heading">
          <div>
            <span className="satellite-eyebrow">Traceable discovery</span>
            <h2>Recent searches</h2>
          </div>
        </div>
        {historyQuery.isError && (
          <QueryError
            message="Search history is unavailable."
            onRetry={() => void historyQuery.refetch()}
          />
        )}
        {historyQuery.data?.length === 0 && (
          <p className="satellite-muted">
            Your searches will be recorded here with their extent, dates,
            filters and product links.
          </p>
        )}
        {historyQuery.data?.map((item) => (
          <button
            className="satellite-history-row"
            key={item.search_id}
            type="button"
            onClick={() => void loadHistory(item.search_id)}
          >
            <span>
              <strong>{item.collection_ids.join(", ")}</strong>
              <small>
                {item.area_source.replaceAll("_", " ")} · {item.datetime}
              </small>
            </span>
            <span>
              {item.discovered_count} discovered · {item.geometry_count}{" "}
              footprints · {item.downloaded_count} downloaded · {item.status}
            </span>
            <span>{formatDate(item.searched_at)}</span>
          </button>
        ))}
      </section>
    </div>
  );
}
