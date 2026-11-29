import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Crosshair,
  Eye,
  EyeOff,
  Layers3,
  MapPin,
  ShieldCheck,
} from "lucide-react";
import { Button } from "../../components/ui/button";
import { api, type StudyArea, type StudyAreaImport } from "../../services/api";
import {
  EmptyPanel,
  LoadingBlock,
  PageHeading,
  QueryError,
  StatusPill,
} from "../app/components";
import { formatDate } from "../app/date-format";
import { useAuth } from "../auth/context";
import { MapCanvas } from "./map-canvas";

const DEFAULT_STUDY_NAME =
  "Netravati–Gurupura estuarine/coastal freshwater region";

export function GeospatialMapPage() {
  const { user } = useAuth();
  const admin = user?.role === "admin";
  const queryClient = useQueryClient();
  const [bbox, setBbox] = useState("");
  const [showUnverified, setShowUnverified] = useState(false);
  const [showBoundary, setShowBoundary] = useState(true);
  const [selectedStationId, setSelectedStationId] = useState<string | null>(
    null,
  );
  const [placementStationId, setPlacementStationId] = useState<string | null>(
    null,
  );
  const [coordinateDraft, setCoordinateDraft] = useState<{
    stationId: string;
    longitude: string;
    latitude: string;
  } | null>(null);
  const [source, setSource] = useState("");
  const [sourceUrl, setSourceUrl] = useState("");
  const [verificationMethod, setVerificationMethod] = useState("");
  const [verificationNotes, setVerificationNotes] = useState("");
  const [studyGeoJson, setStudyGeoJson] = useState("");
  const [studyName, setStudyName] = useState(DEFAULT_STUDY_NAME);
  const [studySlug, setStudySlug] = useState(
    "netravati-gurupura-operational-area",
  );
  const [studyPublisher, setStudyPublisher] = useState("");
  const [studySource, setStudySource] = useState("");
  const [studySourceUrl, setStudySourceUrl] = useState("");
  const [studyLicence, setStudyLicence] = useState("");
  const [studyMethod, setStudyMethod] = useState("");
  const [studyStatus, setStudyStatus] = useState<"draft" | "provisional">(
    "draft",
  );
  const [studySourceAccessedAt, setStudySourceAccessedAt] = useState("");
  const [studyVerificationMethod, setStudyVerificationMethod] = useState("");
  const [geojsonError, setGeojsonError] = useState("");
  const viewportTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const stationsQuery = useQuery({
    queryKey: ["stations"],
    queryFn: api.stations,
  });
  const featureParams = useMemo(() => {
    const params = new URLSearchParams({ limit: "1000" });
    if (bbox) {
      const values = bbox.split(",");
      if (values.length === 4) {
        params.set("west", values[0] ?? "");
        params.set("south", values[1] ?? "");
        params.set("east", values[2] ?? "");
        params.set("north", values[3] ?? "");
      }
    }
    if (showUnverified && admin) params.set("include_unverified", "true");
    return params;
  }, [bbox, showUnverified, admin]);
  const featureQuery = useQuery({
    queryKey: ["station-map-features", bbox, showUnverified && admin],
    queryFn: () => api.stationsGeoJson(featureParams),
    enabled: Boolean(bbox),
  });
  const studyAreasQuery = useQuery({
    queryKey: ["study-areas"],
    queryFn: () => api.studyAreas(),
  });

  useEffect(
    () => () => {
      if (viewportTimer.current) clearTimeout(viewportTimer.current);
    },
    [],
  );

  function onViewportChange(value: string) {
    if (viewportTimer.current) clearTimeout(viewportTimer.current);
    viewportTimer.current = setTimeout(() => setBbox(value), 300);
  }

  const coordinateMutation = useMutation({
    mutationFn: ({
      id,
      longitude,
      latitude,
    }: {
      id: string;
      longitude: number;
      latitude: number;
    }) =>
      api.updateStation(id, {
        longitude,
        latitude,
        coordinate_source: "Administrator-entered coordinate; unverified",
        coordinate_verification_notes:
          "Map placement is provisional and is not a verification record.",
      }),
    onSuccess: async () => {
      setPlacementStationId(null);
      setCoordinateDraft(null);
      await queryClient.invalidateQueries({ queryKey: ["stations"] });
      await queryClient.invalidateQueries({
        queryKey: ["station-map-features"],
      });
    },
  });
  const verifyCoordinateMutation = useMutation({
    mutationFn: () =>
      api.verifyStationCoordinates(selectedStationId!, {
        source,
        source_url: sourceUrl || undefined,
        method: verificationMethod,
        notes: verificationNotes || undefined,
      }),
    onSuccess: async () => {
      setSource("");
      setSourceUrl("");
      setVerificationMethod("");
      setVerificationNotes("");
      await queryClient.invalidateQueries({ queryKey: ["stations"] });
      await queryClient.invalidateQueries({
        queryKey: ["station-map-features"],
      });
    },
  });
  const importStudyMutation = useMutation({
    mutationFn: (payload: StudyAreaImport) => api.importStudyArea(payload),
    onSuccess: async () => {
      setStudyGeoJson("");
      await queryClient.invalidateQueries({ queryKey: ["study-areas"] });
    },
  });
  const activateStudyMutation = useMutation({
    mutationFn: ({ id, active }: { id: string; active: boolean }) =>
      api.setStudyAreaActive(id, active),
    onSuccess: async () =>
      queryClient.invalidateQueries({ queryKey: ["study-areas"] }),
  });
  const verifyStudyMutation = useMutation({
    mutationFn: (id: string) =>
      api.verifyStudyArea(id, studyVerificationMethod),
    onSuccess: async () => {
      setStudyVerificationMethod("");
      await queryClient.invalidateQueries({ queryKey: ["study-areas"] });
    },
  });

  const stations = stationsQuery.data ?? [];
  const mapFeatures = featureQuery.data?.features ?? [];
  const areas = studyAreasQuery.data ?? [];
  const activeArea = areas.find((area) => area.is_active);
  const selectedStation = stations.find(
    (station) => station.id === selectedStationId,
  );
  const selectedFeature = mapFeatures.find(
    (feature) => feature.properties.station_id === selectedStationId,
  );

  const manualLongitude =
    coordinateDraft && coordinateDraft.stationId === selectedStation?.id
      ? coordinateDraft.longitude
      : selectedStation?.longitude == null
        ? ""
        : String(selectedStation.longitude);
  const manualLatitude =
    coordinateDraft && coordinateDraft.stationId === selectedStation?.id
      ? coordinateDraft.latitude
      : selectedStation?.latitude == null
        ? ""
        : String(selectedStation.latitude);

  async function importBoundary(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    let geojson: Record<string, unknown>;
    try {
      geojson = JSON.parse(studyGeoJson) as Record<string, unknown>;
    } catch {
      setGeojsonError("Enter valid GeoJSON before importing.");
      return;
    }
    setGeojsonError("");
    importStudyMutation.mutate({
      name: studyName,
      slug: studySlug,
      source_name: studySource,
      source_publisher: studyPublisher,
      source_url: studySourceUrl || undefined,
      source_accessed_at: studySourceAccessedAt
        ? new Date(studySourceAccessedAt).toISOString()
        : undefined,
      licence: studyLicence,
      processing_method: studyMethod,
      verification_status: studyStatus,
      geojson,
    });
  }

  return (
    <div className="map-page">
      <PageHeading
        eyebrow="Geospatial foundation"
        title="Study area & monitoring locations"
        description="Explore sourced geographic context and registered station locations. Map layers show configured records; the viewport is only a navigation aid."
      />
      {studyAreasQuery.isError && (
        <p className="map-inline-error" role="alert">
          Study-area service unavailable. Boundary configuration could not be
          checked.
        </p>
      )}
      <div className="map-workspace">
        <MapCanvas
          stations={featureQuery.data}
          studyAreas={areas}
          showUnverified={showUnverified}
          showBoundary={showBoundary}
          placementMode={Boolean(placementStationId)}
          selectedStationId={selectedStationId}
          onSelectStation={setSelectedStationId}
          onChooseCoordinate={(longitude, latitude) => {
            if (placementStationId && selectedStation) {
              setCoordinateDraft({
                stationId: selectedStation.id,
                longitude: String(longitude),
                latitude: String(latitude),
              });
            }
            if (placementStationId)
              coordinateMutation.mutate({
                id: placementStationId,
                longitude,
                latitude,
              });
          }}
          onViewportChange={onViewportChange}
        />
        <aside
          className="map-side-panel"
          aria-label="Map layers and selected records"
        >
          <section className="map-panel-section">
            <div className="map-section-title">
              <Layers3 size={17} />
              <h2>Map layers</h2>
            </div>
            <label className="map-layer-toggle">
              <input
                checked
                disabled
                type="checkbox"
                aria-label="Show verified monitoring stations"
              />
              <span className="map-legend-dot map-legend-dot--verified" />
              Verified stations
              <small>
                {
                  mapFeatures.filter(
                    (f) =>
                      f.properties.coordinate_verification_status ===
                      "verified",
                  ).length
                }
              </small>
            </label>
            {admin && (
              <label className="map-layer-toggle">
                <input
                  checked={showUnverified}
                  onChange={(event) => setShowUnverified(event.target.checked)}
                  type="checkbox"
                />
                <span className="map-legend-dot map-legend-dot--unverified" />
                Unverified locations
                <small>
                  {showUnverified
                    ? mapFeatures.filter(
                        (f) =>
                          f.properties.coordinate_verification_status !==
                          "verified",
                      ).length
                    : "hidden"}
                </small>
              </label>
            )}
            <label className="map-layer-toggle">
              <input
                checked={showBoundary}
                onChange={(event) => setShowBoundary(event.target.checked)}
                type="checkbox"
              />
              <span className="map-legend-boundary" />
              Study-area boundary
              <small>
                {studyAreasQuery.isError
                  ? "unavailable"
                  : studyAreasQuery.isPending
                    ? "checking"
                    : activeArea
                      ? activeArea.verification_status
                      : "not configured"}
              </small>
            </label>
            {activeArea && (
              <p className="map-source-note">
                {activeArea.name} · {activeArea.source_publisher}
                {activeArea.source_url && (
                  <>
                    {" "}
                    ·{" "}
                    <a
                      href={activeArea.source_url}
                      target="_blank"
                      rel="noreferrer"
                    >
                      source
                    </a>
                  </>
                )}
              </p>
            )}
          </section>
          <section className="map-panel-section map-panel-section--records">
            <div className="map-section-title">
              <MapPin size={17} />
              <h2>Monitoring stations</h2>
              <span>{stations.length}</span>
            </div>
            {stationsQuery.isError ? (
              <p className="map-inline-error">
                Station service unavailable. Retry after restoring the API.
              </p>
            ) : stationsQuery.isPending ? (
              <LoadingBlock label="Loading monitoring stations" />
            ) : stations.length === 0 ? (
              <p className="map-muted">
                No monitoring stations are registered.
              </p>
            ) : (
              <div className="map-station-list">
                {stations.map((station) => (
                  <button
                    className={
                      "map-station-row " +
                      (selectedStationId === station.id ? "is-selected" : "")
                    }
                    key={station.id}
                    onClick={() => setSelectedStationId(station.id)}
                    type="button"
                  >
                    <span
                      className={
                        "map-legend-dot " +
                        (station.coordinate_verification_status === "verified"
                          ? "map-legend-dot--verified"
                          : "map-legend-dot--unverified")
                      }
                    />
                    <span>
                      <strong>{station.name}</strong>
                      <small>
                        {station.station_code} ·{" "}
                        {station.longitude == null
                          ? "Unlocated"
                          : station.coordinate_verification_status}
                      </small>
                    </span>
                    {station.longitude == null && (
                      <span className="map-unlocated">Unlocated</span>
                    )}
                  </button>
                ))}
              </div>
            )}
          </section>
          {selectedStation && (
            <section className="map-panel-section map-selected-station">
              <div className="map-section-title">
                <Crosshair size={16} />
                <h2>{selectedStation.name}</h2>
              </div>
              <dl className="map-detail-list">
                <div>
                  <dt>Station ID</dt>
                  <dd>{selectedStation.station_code}</dd>
                </div>
                <div>
                  <dt>Coordinates</dt>
                  <dd>
                    {selectedStation.longitude == null
                      ? "No coordinates recorded"
                      : selectedStation.longitude.toFixed(5) +
                        ", " +
                        (selectedStation.latitude?.toFixed(5) ?? "")}
                  </dd>
                </div>
                <div>
                  <dt>Coordinate status</dt>
                  <dd>{selectedStation.coordinate_verification_status}</dd>
                </div>
                {selectedStation.coordinate_source && (
                  <div>
                    <dt>Coordinate source</dt>
                    <dd>{selectedStation.coordinate_source}</dd>
                  </div>
                )}
                <div>
                  <dt>Associated devices</dt>
                  <dd>{selectedStation.device_ids?.length ?? 0}</dd>
                </div>
                <div>
                  <dt>Latest observation</dt>
                  <dd>
                    {selectedFeature?.properties.latest_observation_at_utc
                      ? formatDate(
                          selectedFeature.properties.latest_observation_at_utc,
                        )
                      : "No observation linked"}
                  </dd>
                </div>
              </dl>
              {selectedFeature?.properties.latest_observation_at_utc && (
                <div className="map-latest-reading">
                  <strong>Latest available reading</strong>
                  <span>
                    TDS probe response:{" "}
                    {selectedFeature.properties.latest_tds_probe_voltage_mv ==
                    null
                      ? "—"
                      : selectedFeature.properties.latest_tds_probe_voltage_mv.toFixed(
                          1,
                        ) + " mV"}
                  </span>
                  <span>
                    Water temperature:{" "}
                    {selectedFeature.properties.latest_temperature_valid &&
                    selectedFeature.properties.latest_water_temp_c != null
                      ? selectedFeature.properties.latest_water_temp_c.toFixed(
                          2,
                        ) + " °C"
                      : "not valid / unavailable"}
                  </span>
                  <small>
                    Sample:{" "}
                    {selectedFeature.properties.latest_sample_source?.replaceAll(
                      "_",
                      " ",
                    ) ?? "unclassified"}
                    . Probe voltage is uncalibrated and is not EC, TDS ppm or a
                    seawater-intrusion diagnosis.
                  </small>
                </div>
              )}
              {selectedFeature?.properties.devices.map((device) => (
                <div className="map-device-row" key={device.device_id}>
                  <a
                    href={
                      "/app/devices/" + encodeURIComponent(device.device_id)
                    }
                  >
                    {device.device_id}
                  </a>
                  <StatusPill status={device.status} />
                  <small>
                    {device.last_seen_at
                      ? formatDate(device.last_seen_at)
                      : "No contact yet"}
                  </small>
                </div>
              ))}
              {admin && (
                <div className="map-coordinate-editor">
                  <p className="map-muted">
                    New or changed coordinates remain unverified until a source
                    and verification method are recorded.
                  </p>
                  <label>
                    Longitude
                    <input
                      inputMode="decimal"
                      max="180"
                      min="-180"
                      step="any"
                      type="number"
                      value={manualLongitude}
                      onChange={(event) =>
                        setCoordinateDraft({
                          stationId: selectedStation.id,
                          longitude: event.target.value,
                          latitude: manualLatitude,
                        })
                      }
                    />
                  </label>
                  <label>
                    Latitude
                    <input
                      inputMode="decimal"
                      max="90"
                      min="-90"
                      step="any"
                      type="number"
                      value={manualLatitude}
                      onChange={(event) =>
                        setCoordinateDraft({
                          stationId: selectedStation.id,
                          longitude: manualLongitude,
                          latitude: event.target.value,
                        })
                      }
                    />
                  </label>
                  <Button
                    disabled={
                      !manualLongitude ||
                      !manualLatitude ||
                      coordinateMutation.isPending
                    }
                    onClick={() =>
                      coordinateMutation.mutate({
                        id: selectedStation.id,
                        longitude: Number(manualLongitude),
                        latitude: Number(manualLatitude),
                      })
                    }
                    variant="secondary"
                  >
                    Save coordinates
                  </Button>
                  <Button
                    icon={<MapPin size={15} />}
                    onClick={() => setPlacementStationId(selectedStation.id)}
                    variant={
                      placementStationId === selectedStation.id
                        ? "secondary"
                        : "quiet"
                    }
                  >
                    {placementStationId === selectedStation.id
                      ? "Click map to place"
                      : "Choose point on map"}
                  </Button>
                </div>
              )}
              {admin &&
                selectedStation.coordinate_verification_status !== "verified" &&
                selectedStation.longitude != null && (
                  <form
                    className="map-verify-form"
                    onSubmit={(event) => {
                      event.preventDefault();
                      verifyCoordinateMutation.mutate();
                    }}
                  >
                    <p className="map-warning">
                      Verification needs a traceable source and documented
                      method. Map selection alone remains unverified.
                    </p>
                    <label>
                      Verification source
                      <input
                        required
                        value={source}
                        onChange={(event) => setSource(event.target.value)}
                      />
                    </label>
                    <label>
                      Source URL
                      <input
                        type="url"
                        value={sourceUrl}
                        onChange={(event) => setSourceUrl(event.target.value)}
                      />
                    </label>
                    <label>
                      Method
                      <input
                        required
                        value={verificationMethod}
                        onChange={(event) =>
                          setVerificationMethod(event.target.value)
                        }
                      />
                    </label>
                    <label>
                      Notes
                      <textarea
                        value={verificationNotes}
                        onChange={(event) =>
                          setVerificationNotes(event.target.value)
                        }
                      />
                    </label>
                    <Button
                      disabled={verifyCoordinateMutation.isPending}
                      icon={<ShieldCheck size={15} />}
                      type="submit"
                    >
                      Record verification
                    </Button>
                  </form>
                )}
            </section>
          )}
          {admin && (
            <StudyAreaManager
              areas={areas}
              geojson={studyGeoJson}
              importPending={importStudyMutation.isPending}
              onGeojson={setStudyGeoJson}
              onImport={importBoundary}
              name={studyName}
              onName={setStudyName}
              slug={studySlug}
              onSlug={setStudySlug}
              publisher={studyPublisher}
              onPublisher={setStudyPublisher}
              source={studySource}
              onSource={setStudySource}
              sourceUrl={studySourceUrl}
              onSourceUrl={setStudySourceUrl}
              sourceAccessedAt={studySourceAccessedAt}
              onSourceAccessedAt={setStudySourceAccessedAt}
              licence={studyLicence}
              onLicence={setStudyLicence}
              method={studyMethod}
              onMethod={setStudyMethod}
              status={studyStatus}
              onStatus={setStudyStatus}
              verificationMethod={studyVerificationMethod}
              onVerificationMethod={setStudyVerificationMethod}
              onActivate={(id, active) =>
                activateStudyMutation.mutate({ id, active })
              }
              onVerify={(id) => verifyStudyMutation.mutate(id)}
              error={
                importStudyMutation.error?.message ??
                activateStudyMutation.error?.message ??
                verifyStudyMutation.error?.message
              }
              geojsonError={geojsonError}
              serviceUnavailable={studyAreasQuery.isError}
              loading={studyAreasQuery.isPending}
            />
          )}
        </aside>
      </div>
      {featureQuery.isError && (
        <QueryError
          message="Geospatial station data could not be loaded."
          onRetry={() => void featureQuery.refetch()}
        />
      )}
      {featureQuery.isSuccess &&
        mapFeatures.length === 0 &&
        !showUnverified && (
          <p className="map-footnote">
            No verified, located stations intersect the current map view.
            Unlocated stations remain listed; no coordinates are inferred.
          </p>
        )}
    </div>
  );
}

function StudyAreaManager(props: {
  areas: StudyArea[];
  geojson: string;
  importPending: boolean;
  onGeojson: (value: string) => void;
  onImport: (event: FormEvent<HTMLFormElement>) => void;
  name: string;
  onName: (value: string) => void;
  slug: string;
  onSlug: (value: string) => void;
  publisher: string;
  onPublisher: (value: string) => void;
  source: string;
  onSource: (value: string) => void;
  sourceUrl: string;
  onSourceUrl: (value: string) => void;
  sourceAccessedAt: string;
  onSourceAccessedAt: (value: string) => void;
  licence: string;
  onLicence: (value: string) => void;
  method: string;
  onMethod: (value: string) => void;
  status: "draft" | "provisional";
  onStatus: (value: "draft" | "provisional") => void;
  verificationMethod: string;
  onVerificationMethod: (value: string) => void;
  onActivate: (id: string, active: boolean) => void;
  onVerify: (id: string) => void;
  error?: string;
  geojsonError: string;
  serviceUnavailable: boolean;
  loading: boolean;
}) {
  return (
    <section className="map-panel-section map-boundary-manager">
      <div className="map-section-title">
        <Layers3 size={16} />
        <h2>Boundary management</h2>
      </div>
      {props.areas.length === 0 &&
        !props.serviceUnavailable &&
        !props.loading && (
          <EmptyPanel
            title="Study-area boundary not configured"
            description="The initial map view is only a navigation aid. Import a sourced WGS 84 boundary when a suitable dataset is available."
          />
        )}
      {props.areas.map((area) => (
        <article className="map-boundary-record" key={area.id}>
          <strong>{area.name}</strong>
          <small>
            {area.verification_status} ·{" "}
            {area.is_active ? "active" : "inactive"} · {area.source_name}
          </small>
          {area.verification_status !== "verified" && (
            <div className="map-inline-form">
              <input
                aria-label="Boundary verification method"
                placeholder="Verification method and evidence"
                value={props.verificationMethod}
                onChange={(event) =>
                  props.onVerificationMethod(event.target.value)
                }
              />
              <Button
                disabled={!props.verificationMethod.trim()}
                onClick={() => props.onVerify(area.id)}
                variant="secondary"
              >
                Record verified
              </Button>
            </div>
          )}
          <Button
            onClick={() => props.onActivate(area.id, !area.is_active)}
            variant="quiet"
          >
            {area.is_active ? (
              <>
                <EyeOff size={14} /> Deactivate
              </>
            ) : (
              <>
                <Eye size={14} /> Activate
              </>
            )}
          </Button>
        </article>
      ))}
      <details className="map-import-details">
        <summary>Import a sourced GeoJSON boundary</summary>
        <form className="map-import-form" onSubmit={props.onImport}>
          <p className="map-warning">
            Only import geometry with documented provenance. Imports are not
            automatically verified or activated; invalid geometry is rejected
            without repair.
          </p>
          <label>
            Name
            <input
              required
              value={props.name}
              onChange={(event) => props.onName(event.target.value)}
            />
          </label>
          <label>
            Slug
            <input
              required
              pattern="[a-z0-9]+(?:-[a-z0-9]+)*"
              value={props.slug}
              onChange={(event) => props.onSlug(event.target.value)}
            />
          </label>
          <label>
            Source dataset
            <input
              required
              value={props.source}
              onChange={(event) => props.onSource(event.target.value)}
            />
          </label>
          <label>
            Publisher
            <input
              required
              value={props.publisher}
              onChange={(event) => props.onPublisher(event.target.value)}
            />
          </label>
          <label>
            Source URL
            <input
              type="url"
              value={props.sourceUrl}
              onChange={(event) => props.onSourceUrl(event.target.value)}
            />
          </label>
          <label>
            Source access date
            <input
              type="datetime-local"
              value={props.sourceAccessedAt}
              onChange={(event) => props.onSourceAccessedAt(event.target.value)}
            />
          </label>
          <label>
            Licence or usage restriction
            <input
              required
              value={props.licence}
              onChange={(event) => props.onLicence(event.target.value)}
            />
          </label>
          <label>
            Processing / digitisation method
            <input
              required
              value={props.method}
              onChange={(event) => props.onMethod(event.target.value)}
            />
          </label>
          <label>
            Initial status
            <select
              value={props.status}
              onChange={(event) =>
                props.onStatus(event.target.value as "draft" | "provisional")
              }
            >
              <option value="draft">Draft</option>
              <option value="provisional">Provisional</option>
            </select>
          </label>
          <label>
            GeoJSON (EPSG:4326; Polygon or MultiPolygon)
            <textarea
              required
              rows={8}
              value={props.geojson}
              onChange={(event) => props.onGeojson(event.target.value)}
            />
          </label>
          {props.geojsonError && (
            <p className="map-inline-error" role="alert">
              {props.geojsonError}
            </p>
          )}
          {props.error && (
            <p className="map-inline-error" role="alert">
              {props.error}
            </p>
          )}
          <Button disabled={props.importPending} type="submit">
            Validate and import
          </Button>
        </form>
      </details>
    </section>
  );
}
