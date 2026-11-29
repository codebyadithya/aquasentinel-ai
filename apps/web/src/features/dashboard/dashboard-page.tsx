import {
  Activity,
  Clock3,
  Database,
  Layers,
  MapPinned,
  Radio,
  Satellite,
  Waves,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../../services/api";
import { Badge } from "../../components/ui/badge";
import {
  PageHeading,
  MetricCard,
  QueryError,
  StatusPill,
  SourcePill,
  LoadingBlock,
} from "../app/components";
import { formatDate, formatAge } from "../app/date-format";
import { ReadingDots } from "../app/readings-chart";

export function DashboardPage() {
  const query = useQuery({
    queryKey: ["dashboard", 24],
    queryFn: () => api.dashboard(24),
    refetchInterval: 30_000,
  });
  if (query.isPending)
    return <LoadingBlock label="Loading operational summary" />;
  if (query.isError)
    return (
      <QueryError
        message={query.error.message}
        onRetry={() => void query.refetch()}
      />
    );
  const summary = query.data;
  const observations = summary.recent_readings;

  return (
    <div className="app-page">
      <PageHeading
        eyebrow="Current operations"
        title="A clear view of device activity"
        description="Operational status and measurements from the connected monitoring system."
        action={
          <span className="data-window">
            <Clock3 size={15} />
            Past 24 hours
          </span>
        }
      />
      <section aria-label="Operational metrics" className="metric-grid">
        <MetricCard
          icon={<Radio size={17} />}
          label="Registered devices"
          note="Known to this workspace"
          value={summary.device_counts.registered}
        />
        <MetricCard
          icon={<Activity size={17} />}
          label="Online now"
          note="Contact within the online threshold"
          value={summary.device_counts.online}
        />
        <MetricCard
          icon={<Waves size={17} />}
          label="Observations"
          note="Received in the past 24 hours"
          value={summary.reading_count}
        />
        <MetricCard
          icon={<Clock3 size={17} />}
          label="Latest observation"
          note={
            summary.latest_reading_at_utc
              ? formatDate(summary.latest_reading_at_utc)
              : "No readings recorded"
          }
          value={
            summary.latest_reading_at_utc
              ? new Date(summary.latest_reading_at_utc).toLocaleTimeString([], {
                  hour: "2-digit",
                  minute: "2-digit",
                })
              : "—"
          }
        />
      </section>

      <section
        aria-label="Environmental platform records"
        className="metric-grid"
      >
        <MetricCard
          icon={<Satellite size={17} />}
          label="Catalogue products"
          note="Real provider records discovered"
          value={summary.platform_counts.satellite_products}
        />
        <MetricCard
          icon={<Layers size={17} />}
          label="Processed raster assets"
          note="Persisted outputs only"
          value={summary.platform_counts.raster_assets}
        />
        <MetricCard
          icon={<MapPinned size={17} />}
          label="Verified sampling sites"
          note="Coordinates with recorded verification"
          value={summary.platform_counts.verified_sampling_sites}
        />
        <MetricCard
          icon={<Waves size={17} />}
          label="Field samples"
          note="Stored, active field records"
          value={summary.platform_counts.field_samples}
        />
        <MetricCard
          icon={<Database size={17} />}
          label="Groundwater levels"
          note="Stored groundwater observations"
          value={summary.platform_counts.groundwater_levels}
        />
        <MetricCard
          icon={<Activity size={17} />}
          label="Assessment runs"
          note="Historical run records"
          value={summary.platform_counts.assessment_runs}
        />
      </section>

      <section className="app-section-grid app-section-grid--wide">
        <section
          aria-labelledby="evidence-readiness-title"
          className="app-panel"
        >
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Scientific readiness</p>
              <h2 id="evidence-readiness-title">Evidence availability</h2>
            </div>
            <Link className="panel-link" to="/app/assessments">
              Review readiness
            </Link>
          </div>
          <p className="panel-empty">
            {summary.platform_counts.verified_study_areas > 0
              ? `${summary.platform_counts.verified_study_areas} active study-area boundary record(s) are verified.`
              : "No verified operational study-area boundary is configured."}
          </p>
          <div className="health-summary">
            <span>
              Products{" "}
              <strong>{summary.platform_counts.satellite_products}</strong>
            </span>
            <span>
              Environmental datasets{" "}
              <strong>{summary.platform_counts.environmental_datasets}</strong>
            </span>
            <span>
              Active jobs{" "}
              <strong>{summary.platform_counts.active_processing_jobs}</strong>
            </span>
            <span>
              Failed jobs{" "}
              <strong>{summary.platform_counts.failed_processing_jobs}</strong>
            </span>
            <span>
              Sampling candidates{" "}
              <strong>{summary.platform_counts.sampling_candidates}</strong>
            </span>
          </div>
          <p className="data-integrity-note">
            Record counts describe availability, not scientific completeness or
            validation. GALDIT stays unavailable until all required local inputs
            and an approved profile exist.
          </p>
        </section>
        <section
          aria-labelledby="platform-activity-title"
          className="app-panel"
        >
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Cross-module activity</p>
              <h2 id="platform-activity-title">Recent platform records</h2>
            </div>
          </div>
          {summary.recent_activity.length === 0 ? (
            <p className="panel-empty">
              No satellite, processing, field, assessment, or sampling-plan
              events are recorded.
            </p>
          ) : (
            <div className="recent-observation-list">
              {summary.recent_activity.map((event) => (
                <article
                  className="recent-observation"
                  key={`${event.kind}-${event.id}`}
                >
                  <span className="recent-observation__icon">
                    <Activity size={16} />
                  </span>
                  <div className="recent-observation__main">
                    <strong>{event.title}</strong>
                    <small>
                      {event.created_at_utc
                        ? formatDate(event.created_at_utc)
                        : "Timestamp unavailable"}
                    </small>
                  </div>
                  {event.status && (
                    <Badge
                      tone={event.status === "failed" ? "danger" : "neutral"}
                    >
                      {event.status.replaceAll("_", " ")}
                    </Badge>
                  )}
                  <Link to={event.href}>Open</Link>
                </article>
              ))}
            </div>
          )}
        </section>
      </section>

      <section className="app-section-grid app-section-grid--wide">
        <section aria-labelledby="device-health-title" className="app-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Connectivity</p>
              <h2 id="device-health-title">Device health</h2>
            </div>
            <span className="panel-count">
              {summary.devices.length} devices
            </span>
          </div>
          {summary.devices.length === 0 ? (
            <p className="panel-empty">No devices have been provisioned yet.</p>
          ) : (
            <div className="table-scroll">
              <table className="app-table">
                <thead>
                  <tr>
                    <th>Device</th>
                    <th>State</th>
                    <th>Last contact</th>
                    <th>Source</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.devices.map((device) => (
                    <tr key={device.device_id}>
                      <td>
                        <a
                          className="table-device"
                          href={`/app/devices/${encodeURIComponent(device.device_id)}`}
                        >
                          <strong>
                            {device.device_name || device.device_id}
                          </strong>
                          <small>{device.device_id}</small>
                        </a>
                      </td>
                      <td>
                        <StatusPill status={device.status} />
                      </td>
                      <td>{formatAge(device.seconds_since_contact)}</td>
                      <td>
                        <SourcePill source={device.sample_source} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="health-summary">
            <span>
              <i className="health-summary__dot health-summary__dot--online" />
              Online <strong>{summary.device_counts.online}</strong>
            </span>
            <span>
              <i className="health-summary__dot health-summary__dot--stale" />
              Stale <strong>{summary.device_counts.stale}</strong>
            </span>
            <span>
              <i className="health-summary__dot health-summary__dot--offline" />
              Offline <strong>{summary.device_counts.offline}</strong>
            </span>
            <span>
              <i className="health-summary__dot health-summary__dot--neutral" />
              Never connected{" "}
              <strong>{summary.device_counts.never_connected}</strong>
            </span>
          </div>
        </section>
        <section aria-labelledby="recent-readings-title" className="app-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Latest records</p>
              <h2 id="recent-readings-title">Recent observations</h2>
            </div>
            <a className="panel-link" href="/app/monitor">
              Open monitor <span aria-hidden="true">→</span>
            </a>
          </div>
          {observations.length === 0 ? (
            <p className="panel-empty">
              No sensor readings have arrived. Provision a device and connect
              its firmware to begin receiving observations.
            </p>
          ) : (
            <div className="recent-observation-list">
              {observations.slice(0, 6).map((reading) => (
                <article className="recent-observation" key={reading.id}>
                  <span className="recent-observation__icon">
                    <Waves size={16} />
                  </span>
                  <div className="recent-observation__main">
                    <strong>{reading.device_id}</strong>
                    <small>{formatDate(reading.received_at_utc)}</small>
                  </div>
                  <span className="recent-observation__values">
                    {reading.temperature_valid && reading.water_temp_c !== null
                      ? `${Number(reading.water_temp_c).toFixed(1)} °C`
                      : "Temp invalid"}
                    <small>
                      {Number(reading.tds_probe_voltage_mv).toFixed(0)} mV
                    </small>
                  </span>
                  <SourcePill source={reading.source} />
                </article>
              ))}
            </div>
          )}
        </section>
      </section>

      {observations.length > 1 && (
        <section
          aria-labelledby="trend-title"
          className="app-panel trend-panel"
        >
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Observed values</p>
              <h2 id="trend-title">Recent sensor response</h2>
            </div>
            <Badge tone="warning">Voltage is uncalibrated</Badge>
          </div>
          <ReadingDots field="voltage" readings={observations} />
        </section>
      )}
      <p className="data-integrity-note">
        Demonstration samples and field observations retain separate
        classifications. TDS probe response is shown in millivolts; it is not
        calibrated EC or TDS and does not by itself identify seawater intrusion.
      </p>
    </div>
  );
}
