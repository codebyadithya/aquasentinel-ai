import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Activity, Clock3, Radio } from "lucide-react";
import { api } from "../../services/api";
import { Badge } from "../../components/ui/badge";
import {
  EmptyPanel,
  LoadingBlock,
  PageHeading,
  QueryError,
  SourcePill,
  StatusPill,
} from "../app/components";
import { formatDate, formatAge } from "../app/date-format";
import { ReadingDots } from "../app/readings-chart";

export function DeviceDetailPage() {
  const id = decodeURIComponent(useParams().id ?? "");
  const deviceQuery = useQuery({
    queryKey: ["device", id],
    queryFn: () => api.device(id),
    enabled: Boolean(id),
  });
  const healthQuery = useQuery({
    queryKey: ["health", id],
    queryFn: () => api.health(id),
    enabled: Boolean(id),
    refetchInterval: 15_000,
  });
  const readingsQuery = useQuery({
    queryKey: ["readings", id],
    queryFn: () =>
      api.readings(new URLSearchParams({ device_id: id, limit: "250" })),
    enabled: Boolean(id),
    staleTime: 10_000,
  });
  if (deviceQuery.isPending)
    return <LoadingBlock label="Loading device details" />;
  if (deviceQuery.isError)
    return (
      <QueryError
        message={deviceQuery.error.message}
        onRetry={() => void deviceQuery.refetch()}
      />
    );
  if (healthQuery.isPending || readingsQuery.isPending)
    return <LoadingBlock label="Loading device health and history" />;
  if (healthQuery.isError)
    return (
      <QueryError
        message={healthQuery.error.message}
        onRetry={() => void healthQuery.refetch()}
      />
    );
  if (readingsQuery.isError)
    return (
      <QueryError
        message={readingsQuery.error.message}
        onRetry={() => void readingsQuery.refetch()}
      />
    );
  const device = deviceQuery.data;
  const health = healthQuery.data;
  const readings = readingsQuery.data;
  const latest = readings[0];
  if (!latest) {
    return (
      <div className="app-page">
        <PageHeading
          eyebrow="Registered device"
          title={deviceQuery.data.device_name || deviceQuery.data.device_id}
          description="No observations have been stored for this device."
        />
        <EmptyPanel
          title="No observations recorded"
          description="This device has not submitted a stored reading. Its registration does not imply a sensor measurement."
        />
      </div>
    );
  }

  return (
    <div className="app-page">
      <PageHeading
        eyebrow="Registered device"
        title={device.device_name || device.device_id}
        description={`${device.device_id} · ${device.hardware_model || "Hardware model not reported"}`}
        action={<StatusPill status={health.status} />}
      />
      <div className="detail-metadata-grid">
        <article className="detail-metadata">
          <span>Health status</span>
          <strong>{health.status.replaceAll("_", " ")}</strong>
          <small>{formatAge(health.seconds_since_contact)}</small>
        </article>
        <article className="detail-metadata">
          <span>Last authenticated contact</span>
          <strong>{formatDate(health.last_seen_at)}</strong>
          <small>
            {health.last_ip
              ? `Network peer ${health.last_ip}`
              : "No contact recorded"}
          </small>
        </article>
        <article className="detail-metadata">
          <span>Firmware</span>
          <strong>{device.firmware_version || "Not reported"}</strong>
          <small>{device.status.replaceAll("_", " ")}</small>
        </article>
        <article className="detail-metadata">
          <span>Station association</span>
          <strong>
            {device.station_id ? "Assigned station" : "Unassigned"}
          </strong>
          <small>
            {device.station_id || "No verified coordinates attached"}
          </small>
        </article>
      </div>
      <>
        <section className="device-latest app-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Latest stored observation</p>
              <h2>{formatDate(latest.received_at_utc)}</h2>
            </div>
            <SourcePill source={latest.source} />
          </div>
          <div className="device-latest__values">
            <div>
              <Activity size={17} />
              <span>TDS probe response</span>
              <strong>
                {Number(latest.tds_probe_voltage_mv).toFixed(0)} mV
              </strong>
              <small>Uncalibrated voltage</small>
            </div>
            <div>
              <Radio size={17} />
              <span>Water temperature</span>
              <strong>
                {latest.temperature_valid && latest.water_temp_c !== null
                  ? `${Number(latest.water_temp_c).toFixed(2)} °C`
                  : "Invalid / unavailable"}
              </strong>
              <small>Validity preserved from the device payload</small>
            </div>
            <div>
              <Clock3 size={17} />
              <span>Sampled at</span>
              <strong>{formatDate(latest.sampled_at_utc)}</strong>
              <small>
                Server received {formatDate(latest.received_at_utc)}
              </small>
            </div>
          </div>
        </section>
        {readings.length > 1 && (
          <section className="app-panel trend-panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">
                  Device history · {readings.length} records
                </p>
                <h2>Observed probe response</h2>
              </div>
              <Badge tone="warning">mV</Badge>
            </div>
            <ReadingDots field="voltage" readings={readings} />
          </section>
        )}
        <section className="app-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Measurement record</p>
              <h2>Recent telemetry</h2>
            </div>
          </div>
          <div className="table-scroll">
            <table className="app-table">
              <thead>
                <tr>
                  <th>Received</th>
                  <th>Sequence</th>
                  <th>Temperature</th>
                  <th>Probe response</th>
                  <th>RSSI</th>
                  <th>Source</th>
                </tr>
              </thead>
              <tbody>
                {readings.slice(0, 50).map((reading) => (
                  <tr key={reading.id}>
                    <td>{formatDate(reading.received_at_utc)}</td>
                    <td>{reading.sequence}</td>
                    <td>
                      {reading.temperature_valid &&
                      reading.water_temp_c !== null
                        ? `${Number(reading.water_temp_c).toFixed(2)} °C`
                        : "Invalid / unavailable"}
                    </td>
                    <td>
                      {Number(reading.tds_probe_voltage_mv).toFixed(0)} mV
                    </td>
                    <td>{reading.wifi_rssi_dbm ?? "—"}</td>
                    <td>
                      <SourcePill source={reading.source} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </>
      <p className="data-integrity-note">
        Sensor voltage is an uncalibrated electrical response, not verified EC,
        TDS or salinity. No station coordinate is inferred from device
        connectivity.
      </p>
    </div>
  );
}
