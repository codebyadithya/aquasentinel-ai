import { useMemo, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  ArrowDownToLine,
  CircleHelp,
  Clock3,
  Database,
  Layers3,
  LoaderCircle,
  Play,
  RefreshCw,
  Satellite,
  Shield,
  X,
} from "lucide-react";
import { Button } from "../../components/ui/button";
import {
  api,
  ApiError,
  type EnvironmentalDatasetSummary,
  type ProcessingJobSummary,
} from "../../services/api";
import {
  EmptyPanel,
  LoadingBlock,
  PageHeading,
  QueryError,
} from "../app/components";
import { formatDate } from "../app/date-format";
import { useAuth } from "../auth/context";
import { AnalysisMap } from "./analysis-map";
import "../../styles/analysis.css";

function explainError(error: unknown) {
  return error instanceof ApiError
    ? error.message
    : "The API could not complete this request. Check service readiness and try again.";
}

function JobStatus({ job }: { job: ProcessingJobSummary }) {
  return (
    <span className={`analysis-status analysis-status--${job.status}`}>
      <span aria-hidden="true" />
      {job.status.replaceAll("_", " ")}
    </span>
  );
}

function Bytes({ value }: { value: number }) {
  return (
    <>
      {value < 1_000_000_000
        ? `${(value / 1_000_000).toFixed(1)} MB`
        : `${(value / 1_000_000_000).toFixed(2)} GB`}
    </>
  );
}

export function AnalysisPage() {
  const { user } = useAuth();
  const admin = user?.role === "admin";
  const submitter = admin || user?.role === "operator";
  const queryClient = useQueryClient();
  const [searchId, setSearchId] = useState("");
  const [productId, setProductId] = useState("");
  const [outputs, setOutputs] = useState<string[]>([]);
  const [selectedLayer, setSelectedLayer] = useState("");
  const [layerVisible, setLayerVisible] = useState(true);
  const [opacity, setOpacity] = useState(0.78);
  const [chirpsYear, setChirpsYear] = useState(new Date().getUTCFullYear());
  const [chirpsMonth, setChirpsMonth] = useState(new Date().getUTCMonth() + 1);
  const [file, setFile] = useState<File | null>(null);
  const [uploadMeta, setUploadMeta] = useState({
    dataset_type: "environmental_reference",
    name: "",
    source_name: "",
    licence: "",
    crs: "EPSG:4326",
    source_accessed_at: new Date().toISOString(),
    native_resolution: "",
    units: "",
    source_url: "",
    source_version: "",
    acquisition_period: "",
  });

  const histories = useQuery({
    queryKey: ["satellite-search-history"],
    queryFn: api.satelliteSearchHistory,
  });
  const searchResult = useQuery({
    queryKey: ["satellite-search-result", searchId],
    queryFn: () => api.satelliteSearchResult(searchId),
    enabled: Boolean(searchId),
  });
  const indicators = useQuery({
    queryKey: ["indicator-catalogue"],
    queryFn: api.indicators,
    staleTime: 300_000,
  });
  const jobs = useQuery({
    queryKey: ["processing-jobs"],
    queryFn: api.processingJobs,
    refetchInterval: 5_000,
  });
  const assets = useQuery({
    queryKey: ["raster-assets"],
    queryFn: api.rasterAssets,
    refetchInterval: 15_000,
  });
  const environmental = useQuery({
    queryKey: ["environmental-datasets"],
    queryFn: api.environmentalDatasets,
    refetchInterval: 15_000,
  });
  const sources = useQuery({
    queryKey: ["environmental-sources"],
    queryFn: api.environmentalSources,
    staleTime: 300_000,
  });

  const product =
    searchResult.data?.products.find((item) => item.id === productId) ?? null;
  const productOutputs =
    product?.collection_id === "sentinel-2-l2a"
      ? (indicators.data?.filter((item) =>
          ["ndwi", "mndwi", "ndvi"].includes(item.indicator_id),
        ) ?? [])
      : product?.collection_id === "sentinel-1-grd"
        ? (indicators.data?.filter((item) =>
            ["vv_backscatter", "vh_backscatter"].includes(item.indicator_id),
          ) ?? [])
        : [];
  const selectedAsset = selectedLayer.startsWith("raster:")
    ? (assets.data?.find((item) => item.id === selectedLayer.slice(7)) ?? null)
    : null;
  const selectedDataset = selectedLayer.startsWith("environment:")
    ? (environmental.data?.find(
        (item) => item.id === selectedLayer.slice(12),
      ) ?? null)
    : null;
  const activeJobs = (jobs.data ?? []).filter((job) =>
    [
      "queued",
      "downloading",
      "validating",
      "preprocessing",
      "calculating",
      "publishing",
    ].includes(job.status),
  );
  const queryFailure =
    jobs.isError ||
    assets.isError ||
    environmental.isError ||
    histories.isError ||
    indicators.isError;

  const refreshWorkspace = () => {
    void queryClient.invalidateQueries({ queryKey: ["processing-jobs"] });
    void queryClient.invalidateQueries({ queryKey: ["raster-assets"] });
    void queryClient.invalidateQueries({
      queryKey: ["environmental-datasets"],
    });
    void queryClient.invalidateQueries({
      queryKey: ["satellite-search-history"],
    });
  };
  const submit = useMutation({
    mutationFn: api.submitProcessingJob,
    onSuccess: refreshWorkspace,
  });
  const cancel = useMutation({
    mutationFn: api.cancelProcessingJob,
    onSuccess: refreshWorkspace,
  });
  const chirps = useMutation({
    mutationFn: ({ year, month }: { year: number; month: number }) =>
      api.queueChirpsMonth(year, month),
    onSuccess: refreshWorkspace,
  });
  const importRaster = useMutation({
    mutationFn: ({
      upload,
      metadata,
    }: {
      upload: File;
      metadata: Record<string, string>;
    }) => api.importEnvironmentalRaster(upload, metadata),
    onSuccess: () => {
      setFile(null);
      refreshWorkspace();
    },
  });

  function toggleOutput(id: string) {
    setOutputs((current) =>
      current.includes(id)
        ? current.filter((item) => item !== id)
        : [...current, id],
    );
  }

  function submitProcessing(event: FormEvent) {
    event.preventDefault();
    if (!product || !searchId || outputs.length === 0) return;
    if (
      !window.confirm(
        `Queue ${product.external_item_id} for explicit product download and processing? CDSE access and processing dependencies will be checked by the worker.`,
      )
    )
      return;
    submit.mutate({
      product_id: product.id,
      search_id: searchId,
      requested_outputs: outputs,
    });
  }

  function submitImport(event: FormEvent) {
    event.preventDefault();
    if (!file) return;
    const metadata = {
      ...uploadMeta,
      source_accessed_at: new Date(uploadMeta.source_accessed_at).toISOString(),
    };
    importRaster.mutate({ upload: file, metadata });
  }

  const dates = useMemo(
    () => Array.from({ length: 12 }, (_, index) => index + 1),
    [],
  );

  return (
    <div className="analysis-page">
      <PageHeading
        eyebrow="Environmental data processing"
        title="Environmental Layers"
        description="Submit selected observations, track durable processing jobs, and inspect provenance-backed raster layers. No derived layer is a direct salinity measurement."
        action={
          <span className="analysis-heading-tag">
            <Layers3 size={15} /> Processing workspace
          </span>
        }
      />
      <div className="analysis-science-note">
        <Shield size={17} />
        <span>
          Surface indices, SAR backscatter, elevation and rainfall are
          contextual datasets. They do not prove groundwater salinity or
          seawater intrusion.
        </span>
      </div>

      {queryFailure && (
        <QueryError
          message="Some workspace records could not be loaded. Values are never replaced with demo data."
          onRetry={refreshWorkspace}
        />
      )}

      <div className="analysis-grid">
        <section
          className="analysis-panel analysis-panel--processing"
          aria-labelledby="processing-heading"
        >
          <div className="analysis-panel__heading">
            <span className="analysis-icon">
              <Satellite size={17} />
            </span>
            <div>
              <h2 id="processing-heading">Selected satellite product</h2>
              <p>
                Only products from a completed catalogue search are eligible.
              </p>
            </div>
          </div>
          {!submitter && (
            <div className="analysis-muted-note">
              Your viewer role allows inspection; only administrators and
              operators may queue processing.
            </div>
          )}
          <form className="analysis-form" onSubmit={submitProcessing}>
            <label>
              Catalogue search
              <select
                value={searchId}
                onChange={(event) => {
                  setSearchId(event.target.value);
                  setProductId("");
                  setOutputs([]);
                }}
              >
                <option value="">Choose a completed search</option>
                {(histories.data ?? [])
                  .filter((row) => row.status === "succeeded")
                  .map((row) => (
                    <option key={row.search_id} value={row.search_id}>
                      {row.collection_ids.join(", ")} ·{" "}
                      {formatDate(row.searched_at)} · {row.result_count} loaded
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Product
              <select
                value={productId}
                disabled={!searchId || searchResult.isPending}
                onChange={(event) => {
                  setProductId(event.target.value);
                  setOutputs([]);
                }}
              >
                <option value="">Choose a discovered product</option>
                {(searchResult.data?.products ?? []).map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.title ?? item.external_item_id} · {item.collection_id}{" "}
                    ·{" "}
                    {item.acquired_at
                      ? formatDate(item.acquired_at)
                      : "time unavailable"}
                  </option>
                ))}
              </select>
            </label>
            {product && (
              <div className="analysis-product-summary">
                <strong>{product.collection_id}</strong>
                <span>{product.external_item_id}</span>
                <small>
                  Acquired{" "}
                  {product.acquired_at
                    ? formatDate(product.acquired_at)
                    : "timestamp unavailable"}{" "}
                  · This submits an explicit download request, not an immediate
                  browser download.
                </small>
              </div>
            )}
            {productOutputs.length > 0 && (
              <fieldset className="analysis-output-options">
                <legend>Requested outputs</legend>
                {productOutputs.map((item) => (
                  <label key={item.indicator_id}>
                    <input
                      type="checkbox"
                      checked={outputs.includes(item.indicator_id)}
                      onChange={() => toggleOutput(item.indicator_id)}
                    />
                    <span>
                      <strong>{item.name}</strong>
                      <small>
                        {item.formula} · {item.output_resolution_m} m output
                        grid · {item.units}
                      </small>
                    </span>
                  </label>
                ))}
              </fieldset>
            )}
            {product?.collection_id === "sentinel-2-l1c" && (
              <p className="analysis-inline-warning">
                Sentinel-2 L1C processing is not enabled. Select an L2A item for
                the current optical profile.
              </p>
            )}
            {submit.error && (
              <p className="analysis-inline-error" role="alert">
                {explainError(submit.error)}
              </p>
            )}
            <Button
              type="submit"
              disabled={
                !submitter || !product || !outputs.length || submit.isPending
              }
              icon={
                submit.isPending ? (
                  <LoaderCircle size={16} className="analysis-spin" />
                ) : (
                  <Play size={16} />
                )
              }
            >
              Queue processing
            </Button>
          </form>
          <div className="analysis-dependency-box">
            <CircleHelp size={16} />
            <span>
              Actual downloads require configured server-side CDSE account
              credentials. Sentinel-1 also requires SNAP GPT. Rasterio/GDAL
              support is installed separately in the worker environment.
            </span>
          </div>
        </section>

        <section
          className="analysis-panel analysis-panel--jobs"
          aria-labelledby="jobs-heading"
        >
          <div className="analysis-panel__heading">
            <span className="analysis-icon">
              <Activity size={17} />
            </span>
            <div>
              <h2 id="jobs-heading">Processing jobs</h2>
              <p>{activeJobs.length} active · database-backed status</p>
            </div>
            <Button
              variant="quiet"
              className="analysis-compact-button"
              icon={<RefreshCw size={14} />}
              onClick={() => void jobs.refetch()}
            >
              Refresh
            </Button>
          </div>
          {jobs.isPending ? (
            <LoadingBlock label="Loading processing jobs" />
          ) : (jobs.data?.length ?? 0) === 0 ? (
            <EmptyPanel
              title="No processing jobs"
              description="Choose a product from a completed catalogue search to submit an explicit processing request."
            />
          ) : (
            <div className="analysis-job-list">
              {jobs.data?.map((job) => (
                <article className="analysis-job" key={job.id}>
                  <div className="analysis-job__top">
                    <div>
                      <JobStatus job={job} />
                      <small>{job.processing_type.replaceAll("_", " ")}</small>
                    </div>
                    <time>{formatDate(job.created_at)}</time>
                  </div>
                  <div
                    className="analysis-progress"
                    role="progressbar"
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={job.progress_percent}
                  >
                    <span style={{ width: `${job.progress_percent}%` }} />
                  </div>
                  <div className="analysis-job__meta">
                    <span>{job.current_stage.replaceAll("_", " ")}</span>
                    <span>{job.progress_percent}%</span>
                  </div>
                  {job.error_detail && (
                    <p className="analysis-inline-warning">
                      {job.error_detail}
                    </p>
                  )}
                  {job.status === "blocked_dependency" && (
                    <p className="analysis-inline-warning">
                      Dependency/configuration is missing; no raster output was
                      published.
                    </p>
                  )}
                  {submitter &&
                    [
                      "queued",
                      "downloading",
                      "validating",
                      "preprocessing",
                      "calculating",
                      "publishing",
                    ].includes(job.status) && (
                      <button
                        className="analysis-text-button"
                        disabled={cancel.isPending}
                        onClick={() => cancel.mutate(job.id)}
                        type="button"
                      >
                        <X size={14} /> Cancel request
                      </button>
                    )}
                </article>
              ))}
            </div>
          )}
        </section>

        <section
          className="analysis-panel analysis-panel--sources"
          aria-labelledby="env-heading"
        >
          <div className="analysis-panel__heading">
            <span className="analysis-icon">
              <Database size={17} />
            </span>
            <div>
              <h2 id="env-heading">Environmental datasets</h2>
              <p>Source availability is separate from locally ingested data.</p>
            </div>
          </div>
          {sources.isPending ? (
            <LoadingBlock label="Checking environmental data sources" />
          ) : (
            <div className="analysis-source-list">
              {(sources.data ?? []).map((source) => (
                <article className="analysis-source" key={source.source_id}>
                  <div>
                    <strong>{source.name}</strong>
                    <span
                      className={`analysis-source__availability ${source.source_adapter_available ? "is-available" : ""}`}
                    >
                      {source.source_adapter_available
                        ? "Source adapter available; dataset not yet ingested"
                        : "Automated source adapter unavailable"}
                    </span>
                  </div>
                  <p>
                    {source.native_resolution} · {source.units}
                  </p>
                  <small>{source.limitations}</small>
                  {source.source_id === "chirps-v3" && submitter && (
                    <div className="analysis-chirps-form">
                      <label>
                        Year
                        <input
                          type="number"
                          min="1981"
                          max={new Date().getUTCFullYear()}
                          value={chirpsYear}
                          onChange={(event) =>
                            setChirpsYear(Number(event.target.value))
                          }
                        />
                      </label>
                      <label>
                        Month
                        <select
                          value={chirpsMonth}
                          onChange={(event) =>
                            setChirpsMonth(Number(event.target.value))
                          }
                        >
                          {dates.map((month) => (
                            <option key={month} value={month}>
                              {String(month).padStart(2, "0")}
                            </option>
                          ))}
                        </select>
                      </label>
                      <Button
                        disabled={chirps.isPending}
                        onClick={() => {
                          if (
                            window.confirm(
                              `Queue retrieval of the published CHIRPS v3 monthly ${chirpsYear}-${String(chirpsMonth).padStart(2, "0")} raster? It will retain its native 0.05° global grid.`,
                            )
                          )
                            chirps.mutate({
                              year: chirpsYear,
                              month: chirpsMonth,
                            });
                        }}
                        icon={
                          chirps.isPending ? (
                            <LoaderCircle size={14} className="analysis-spin" />
                          ) : (
                            <ArrowDownToLine size={14} />
                          )
                        }
                      >
                        Queue month
                      </Button>
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
          {chirps.error && (
            <p className="analysis-inline-error" role="alert">
              {explainError(chirps.error)}
            </p>
          )}
          {admin && (
            <details className="analysis-import">
              <summary>Import a sourced environmental GeoTIFF</summary>
              <p>
                Provide real source, licence, CRS, resolution, units, period and
                access date. The API validates the raster before storing it
                privately.
              </p>
              <form onSubmit={submitImport}>
                <div className="analysis-form-grid">
                  <label>
                    Dataset name
                    <input
                      required
                      value={uploadMeta.name}
                      onChange={(event) =>
                        setUploadMeta({
                          ...uploadMeta,
                          name: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label>
                    Dataset type
                    <input
                      required
                      value={uploadMeta.dataset_type}
                      onChange={(event) =>
                        setUploadMeta({
                          ...uploadMeta,
                          dataset_type: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label>
                    Source / publisher
                    <input
                      required
                      value={uploadMeta.source_name}
                      onChange={(event) =>
                        setUploadMeta({
                          ...uploadMeta,
                          source_name: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label>
                    Licence / restrictions
                    <input
                      required
                      value={uploadMeta.licence}
                      onChange={(event) =>
                        setUploadMeta({
                          ...uploadMeta,
                          licence: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label>
                    CRS
                    <input
                      required
                      value={uploadMeta.crs}
                      onChange={(event) =>
                        setUploadMeta({
                          ...uploadMeta,
                          crs: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label>
                    Native resolution
                    <input
                      value={uploadMeta.native_resolution}
                      onChange={(event) =>
                        setUploadMeta({
                          ...uploadMeta,
                          native_resolution: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label>
                    Units
                    <input
                      value={uploadMeta.units}
                      onChange={(event) =>
                        setUploadMeta({
                          ...uploadMeta,
                          units: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label>
                    Source version
                    <input
                      value={uploadMeta.source_version}
                      onChange={(event) =>
                        setUploadMeta({
                          ...uploadMeta,
                          source_version: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label>
                    Acquisition period
                    <input
                      value={uploadMeta.acquisition_period}
                      onChange={(event) =>
                        setUploadMeta({
                          ...uploadMeta,
                          acquisition_period: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label>
                    Source URL
                    <input
                      type="url"
                      value={uploadMeta.source_url}
                      onChange={(event) =>
                        setUploadMeta({
                          ...uploadMeta,
                          source_url: event.target.value,
                        })
                      }
                    />
                  </label>
                  <label>
                    Source accessed at
                    <input
                      type="datetime-local"
                      required
                      onChange={(event) =>
                        setUploadMeta({
                          ...uploadMeta,
                          source_accessed_at: event.target.value,
                        })
                      }
                    />
                  </label>
                </div>
                <label className="analysis-file-input">
                  GeoTIFF file
                  <input
                    required
                    accept=".tif,.tiff,image/tiff"
                    type="file"
                    onChange={(event) =>
                      setFile(event.target.files?.[0] ?? null)
                    }
                  />
                </label>
                <Button
                  type="submit"
                  disabled={!file || importRaster.isPending}
                  icon={
                    importRaster.isPending ? (
                      <LoaderCircle size={15} className="analysis-spin" />
                    ) : (
                      <Database size={15} />
                    )
                  }
                >
                  Validate and import
                </Button>
              </form>
              {importRaster.error && (
                <p className="analysis-inline-error" role="alert">
                  {explainError(importRaster.error)}
                </p>
              )}
            </details>
          )}
        </section>

        <section
          className="analysis-panel analysis-panel--catalogue"
          aria-labelledby="catalogue-heading"
        >
          <div className="analysis-panel__heading">
            <span className="analysis-icon">
              <Layers3 size={17} />
            </span>
            <div>
              <h2 id="catalogue-heading">Available raster layers</h2>
              <p>
                Only outputs that exist in the authenticated catalogue are
                listed.
              </p>
            </div>
          </div>
          {assets.isPending || environmental.isPending ? (
            <LoadingBlock label="Loading raster catalogue" />
          ) : (
            <>
              {!(assets.data?.length || environmental.data?.length) ? (
                <EmptyPanel
                  title="No raster layers available"
                  description="Completed processing outputs and validated environmental imports will appear here. No previews are generated in their absence."
                />
              ) : (
                <div className="analysis-layer-list">
                  {(assets.data ?? []).map((asset) => (
                    <div
                      key={asset.id}
                      className={`analysis-layer-row ${selectedLayer === `raster:${asset.id}` ? "is-selected" : ""}`}
                    >
                      <button
                        aria-pressed={selectedLayer === `raster:${asset.id}`}
                        className="analysis-layer-row__select"
                        onClick={() => setSelectedLayer(`raster:${asset.id}`)}
                        type="button"
                      >
                        <span className="analysis-layer-row__mark">
                          <Layers3 size={16} />
                        </span>
                        <span>
                          <strong>{asset.indicator_id.toUpperCase()}</strong>
                          <small>
                            {asset.dataset_type} · EPSG:
                            {asset.crs_epsg ?? "unknown"} ·{" "}
                            {asset.resolution_x ?? "?"} ×{" "}
                            {asset.resolution_y ?? "?"} map units
                          </small>
                          <small>
                            {asset.file_format} ·{" "}
                            <Bytes value={asset.file_size_bytes} /> ·{" "}
                            {formatDate(asset.created_at)}
                          </small>
                        </span>
                      </button>
                      <a
                        aria-label={`Download ${asset.indicator_id} raster`}
                        href={`/api/v1/rasters/${encodeURIComponent(asset.id)}/download`}
                      >
                        <ArrowDownToLine size={15} />
                      </a>
                    </div>
                  ))}
                  {(environmental.data ?? []).map(
                    (dataset: EnvironmentalDatasetSummary) => (
                      <div
                        key={dataset.id}
                        className={`analysis-layer-row ${selectedLayer === `environment:${dataset.id}` ? "is-selected" : ""}`}
                      >
                        <button
                          aria-pressed={
                            selectedLayer === `environment:${dataset.id}`
                          }
                          className="analysis-layer-row__select"
                          onClick={() =>
                            setSelectedLayer(`environment:${dataset.id}`)
                          }
                          type="button"
                        >
                          <span className="analysis-layer-row__mark analysis-layer-row__mark--rain">
                            <Database size={16} />
                          </span>
                          <span>
                            <strong>{dataset.name}</strong>
                            <small>
                              {dataset.source_name} ·{" "}
                              {dataset.acquisition_period ??
                                "period unavailable"}
                            </small>
                            <small>
                              {dataset.native_resolution ??
                                "resolution unspecified"}{" "}
                              · {dataset.units ?? "units unavailable"} ·{" "}
                              {formatDate(dataset.created_at)}
                            </small>
                          </span>
                        </button>
                        <a
                          aria-label={`Download ${dataset.name}`}
                          href={`/api/v1/environmental-datasets/${encodeURIComponent(dataset.id)}/download`}
                        >
                          <ArrowDownToLine size={15} />
                        </a>
                      </div>
                    ),
                  )}
                </div>
              )}
            </>
          )}
        </section>
      </div>

      <section
        className="analysis-panel analysis-map-panel"
        aria-labelledby="map-heading"
      >
        <div className="analysis-panel__heading">
          <span className="analysis-icon">
            <Layers3 size={17} />
          </span>
          <div>
            <h2 id="map-heading">Raster inspection</h2>
            <p>
              Authenticated map tiles; map position is a viewport hint until a
              sourced raster is selected.
            </p>
          </div>
        </div>
        <div className="analysis-map-toolbar">
          <strong>
            {selectedAsset?.indicator_id.toUpperCase() ??
              selectedDataset?.name ??
              "No layer selected"}
          </strong>
          <label className="analysis-toggle">
            <input
              type="checkbox"
              checked={layerVisible}
              disabled={!selectedLayer}
              onChange={(event) => setLayerVisible(event.target.checked)}
            />{" "}
            Layer visible
          </label>
          <label className="analysis-opacity">
            Opacity{" "}
            <input
              type="range"
              min="0"
              max="1"
              step="0.05"
              value={opacity}
              onChange={(event) => setOpacity(Number(event.target.value))}
            />
            <span>{Math.round(opacity * 100)}%</span>
          </label>
        </div>
        <AnalysisMap
          asset={selectedAsset}
          dataset={selectedDataset}
          visible={layerVisible}
          opacity={opacity}
        />
        {selectedAsset && (
          <div className="analysis-layer-metadata">
            <span>
              <strong>Units</strong>{" "}
              {selectedAsset.band_metadata
                ?.map((band) => (band as { units?: string }).units)
                .filter(Boolean)
                .join(", ") || "See source metadata"}
            </span>
            <span>
              <strong>Quality</strong>{" "}
              {String(
                selectedAsset.quality_metadata?.mask_method ??
                  selectedAsset.quality_metadata?.coefficient ??
                  "Metadata available",
              )}
            </span>
            <span>
              <strong>Range</strong>{" "}
              {String(selectedAsset.statistics?.minimum ?? "—")} to{" "}
              {String(selectedAsset.statistics?.maximum ?? "—")}
            </span>
            <span>
              <strong>Lineage</strong> Product{" "}
              {String(selectedAsset.provenance?.stac_item_id ?? "unavailable")}{" "}
              · job {selectedAsset.processing_job_id ?? "unavailable"}
            </span>
          </div>
        )}
        {selectedDataset && (
          <div className="analysis-layer-metadata">
            <span>
              <strong>Source</strong> {selectedDataset.source_name}
            </span>
            <span>
              <strong>Native grid</strong>{" "}
              {selectedDataset.native_resolution ?? "unspecified"}
            </span>
            <span>
              <strong>Units / period</strong>{" "}
              {selectedDataset.units ?? "unspecified"} ·{" "}
              {selectedDataset.acquisition_period ?? "unspecified"}
            </span>
            <span>
              <strong>Licence</strong> {selectedDataset.licence}
            </span>
          </div>
        )}
        {selectedAsset &&
          ["ndwi", "mndwi", "ndvi"].includes(selectedAsset.indicator_id) && (
            <div className="analysis-legend">
              <div>
                <span>−1</span>
                <i className="analysis-legend__diverging" />
                <span>+1</span>
              </div>
              <small>
                Continuous spectral index · dimensionless · not salinity or a
                validated water-quality value
              </small>
            </div>
          )}
        {selectedDataset?.dataset_type === "precipitation_monthly" && (
          <div className="analysis-legend">
            <div>
              <span>Lower</span>
              <i className="analysis-legend__rain" />
              <span>Higher</span>
            </div>
            <small>
              Precipitation estimate · mm/month · native 0.05° source grid; no
              10 m resampling
            </small>
          </div>
        )}
      </section>

      <section
        className="analysis-guidance"
        aria-label="Processing limitations"
      >
        <AlertTriangle size={17} />
        <p>
          <strong>Scientific interpretation:</strong> NDWI/MNDWI are surface
          spectral indicators, NDVI is vegetation context, Sentinel-1 Sigma0 is
          radar backscatter, Copernicus DEM GLO-90 is a digital surface model,
          and CHIRPS is gridded satellite/gauge rainfall. None measures
          underground salinity. Product acquisition timestamps, source
          resolution, processing parameters and quality masks remain attached to
          each output.
        </p>
        <Clock3 size={16} />
        <span>
          Satellite jobs are on-demand and asynchronous; IoT sampling cadence
          remains independent.
        </span>
      </section>
    </div>
  );
}
