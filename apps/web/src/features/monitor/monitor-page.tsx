import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Clock3, Radio, RefreshCw, Waves } from "lucide-react";
import { api, type Reading } from "../../services/api";
import { Button } from "../../components/ui/button";
import { Badge } from "../../components/ui/badge";
import {
  EmptyPanel,
  LoadingBlock,
  PageHeading,
  QueryError,
  SourcePill,
} from "../app/components";
import { formatDate } from "../app/date-format";
import { MonitorTrendChart } from "../app/readings-chart";

type LinkState =
  | "connecting"
  | "syncing"
  | "live"
  | "reconnecting"
  | "disconnected";

function readingFromEvent(event: Record<string, unknown>): Reading | null {
  if (
    event.type !== "sensor.reading.accepted" ||
    typeof event.reading_id !== "string"
  )
    return null;
  return {
    id: event.reading_id,
    device_id: String(event.device_id),
    station_id: typeof event.station_id === "string" ? event.station_id : null,
    boot_id: String(event.boot_id),
    sequence: Number(event.sequence),
    sampled_at_utc:
      typeof event.sampled_at_utc === "string" ? event.sampled_at_utc : null,
    received_at_utc: String(event.received_at_utc),
    tds_adc_raw: Number(event.tds_adc_raw),
    tds_probe_voltage_mv: Number(event.tds_probe_voltage_mv),
    water_temp_c:
      typeof event.water_temp_c === "number" ? event.water_temp_c : null,
    temperature_valid: event.temperature_valid === true,
    calibration_status: String(event.calibration_status),
    source: event.source as Reading["source"],
    wifi_rssi_dbm:
      typeof event.wifi_rssi_dbm === "number" ? event.wifi_rssi_dbm : null,
  };
}

export function MonitorPage() {
  const queryClient = useQueryClient();
  const devicesQuery = useQuery({
    queryKey: ["devices"],
    queryFn: api.devices,
    staleTime: 15_000,
  });
  const [selectedId, setSelectedId] = useState("");
  const [retryNonce, setRetryNonce] = useState(0);
  const [linkState, setLinkState] = useState<LinkState>("connecting");
  const [lastUpdate, setLastUpdate] = useState<number | null>(null);
  const attempts = useRef(0);
  const effectiveId = selectedId || devicesQuery.data?.[0]?.device_id || "";
  const readingKey = useMemo(
    () => ["readings", effectiveId] as const,
    [effectiveId],
  );
  const readingsQuery = useQuery({
    queryKey: readingKey,
    queryFn: () =>
      api.readings(
        new URLSearchParams({ device_id: effectiveId, limit: "250" }),
      ),
    enabled: Boolean(effectiveId),
    staleTime: 10_000,
  });

  useEffect(() => {
    if (!effectiveId) return;
    let alive = true;
    let syncing = true;
    let reconnectTimer: number | undefined;
    const backlog: Record<string, unknown>[] = [];
    const scheme = window.location.protocol === "https:" ? "wss:" : "ws:";
    const socket = new WebSocket(
      `${scheme}//${window.location.host}/api/v1/telemetry/ws`,
    );

    const acceptEvent = (raw: Record<string, unknown>) => {
      if (raw.type === "heartbeat") return;
      const reading = readingFromEvent(raw);
      if (!reading || reading.device_id !== effectiveId) return;
      setLastUpdate(Date.now());
      queryClient.setQueryData<Reading[]>(readingKey, (previous = []) =>
        [reading, ...previous.filter((item) => item.id !== reading.id)].slice(
          0,
          250,
        ),
      );
    };

    socket.onopen = () => {
      if (!alive) return;
      setLinkState("syncing");
      void queryClient
        .invalidateQueries({ queryKey: readingKey })
        .then(() => {
          if (!alive) return;
          if (socket.readyState !== WebSocket.OPEN) return;
          syncing = false;
          const snapshot = queryClient.getQueryData<Reading[]>(readingKey)?.[0];
          if (snapshot) setLastUpdate(Date.parse(snapshot.received_at_utc));
          backlog.splice(0).forEach(acceptEvent);
          attempts.current = 0;
          setLinkState("live");
        })
        .catch(() => {
          if (alive) socket.close();
        });
    };
    socket.onmessage = (message) => {
      try {
        const event = JSON.parse(String(message.data)) as Record<
          string,
          unknown
        >;
        if (syncing) {
          if (backlog.length === 32) backlog.shift();
          backlog.push(event);
        } else acceptEvent(event);
      } catch {
        // Ignore malformed or non-JSON frames; no telemetry state is inferred.
      }
    };
    socket.onerror = () => setLinkState("reconnecting");
    socket.onclose = () => {
      if (!alive) return;
      attempts.current += 1;
      if (attempts.current > 8) {
        setLinkState("disconnected");
        return;
      }
      const delay = Math.min(1000 * 2 ** (attempts.current - 1), 30_000);
      setLinkState("reconnecting");
      reconnectTimer = window.setTimeout(
        () => setRetryNonce((value) => value + 1),
        delay,
      );
    };
    return () => {
      alive = false;
      if (reconnectTimer) window.clearTimeout(reconnectTimer);
      socket.close();
    };
  }, [effectiveId, queryClient, readingKey, retryNonce]);

  const readings = readingsQuery.data ?? [];
  const latest = readings[0];
  if (devicesQuery.isPending)
    return <LoadingBlock label="Loading devices for live monitoring" />;
  if (devicesQuery.isError)
    return (
      <QueryError
        message={devicesQuery.error.message}
        onRetry={() => void devicesQuery.refetch()}
      />
    );

  return (
    <div className="app-page">
      <PageHeading
        eyebrow="IoT telemetry"
        title="Live monitoring"
        description="Recent readings from authenticated devices, with server receipt times and source classification preserved."
        action={
          <span
            className={`telemetry-state telemetry-state--${linkState}`}
            role="status"
          >
            <i />
            {linkState === "live"
              ? "Live connection"
              : linkState === "syncing"
                ? "Refreshing snapshot"
                : linkState === "connecting"
                  ? "Connecting"
                  : linkState === "disconnected"
                    ? "Disconnected"
                    : "Reconnecting"}
          </span>
        }
      />
      {devicesQuery.data.length === 0 ? (
        <EmptyPanel
          title="No devices are registered"
          description="An administrator can provision the ESP32 before telemetry appears here."
        />
      ) : (
        <>
          <div className="monitor-toolbar">
            <label className="monitor-device-select">
              <span>Monitoring device</span>
              <select
                className="input"
                onChange={(event) => setSelectedId(event.target.value)}
                value={effectiveId}
              >
                {devicesQuery.data.map((device) => (
                  <option key={device.device_id} value={device.device_id}>
                    {device.device_name || device.device_id}
                  </option>
                ))}
              </select>
            </label>
            <div className="monitor-toolbar__meta">
              <span>
                <Radio size={15} />
                {effectiveId}
              </span>
              <span>
                <Clock3 size={15} />
                Last update{" "}
                {lastUpdate
                  ? formatDate(new Date(lastUpdate).toISOString())
                  : "—"}
              </span>
              <Button
                icon={<RefreshCw size={15} />}
                onClick={() => void readingsQuery.refetch()}
                variant="quiet"
              >
                Refresh history
              </Button>
            </div>
          </div>
          {readingsQuery.isPending ? (
            <LoadingBlock label="Loading telemetry history" />
          ) : readingsQuery.isError ? (
            <QueryError
              message={readingsQuery.error.message}
              onRetry={() => void readingsQuery.refetch()}
            />
          ) : readings.length === 0 ? (
            <EmptyPanel
              title="Waiting for the first observation"
              description="Confirm that this device has a provisioned token, is connected to the same local network as the API, and is sending its readings to the backend."
            />
          ) : (
            <>
              <div className="monitor-metric-grid">
                <article className="monitor-metric">
                  <span>
                    <Waves size={16} />
                    Water temperature
                  </span>
                  <strong>
                    {latest?.temperature_valid && latest.water_temp_c !== null
                      ? `${Number(latest.water_temp_c).toFixed(2)} °C`
                      : "Invalid / unavailable"}
                  </strong>
                  <small>DS18B20 · latest valid sample only</small>
                </article>
                <article className="monitor-metric">
                  <span>
                    <Activity size={16} />
                    TDS probe response
                  </span>
                  <strong>
                    {latest
                      ? `${Number(latest.tds_probe_voltage_mv).toFixed(0)} mV`
                      : "—"}
                  </strong>
                  <small>Uncalibrated electrical output · not EC or TDS</small>
                </article>
                <article className="monitor-metric">
                  <span>
                    <Radio size={16} />
                    Wi-Fi signal
                  </span>
                  <strong>
                    {latest?.wifi_rssi_dbm != null
                      ? `${latest.wifi_rssi_dbm} dBm`
                      : "Not reported"}
                  </strong>
                  <small>Optional device-reported signal strength</small>
                </article>
                <article className="monitor-metric">
                  <span>
                    <Clock3 size={16} />
                    Server received
                  </span>
                  <strong className="monitor-metric__time">
                    {latest ? formatDate(latest.received_at_utc) : "—"}
                  </strong>
                  <small>Device sample time remains separate</small>
                </article>
              </div>
              <section className="app-panel trend-panel">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">
                      Stored observations · {readings.length}
                    </p>
                    <h2>Probe response through time</h2>
                  </div>
                  <Badge tone="warning">mV · uncalibrated</Badge>
                </div>
                <MonitorTrendChart field="voltage" readings={readings} />
              </section>
              <section className="app-panel trend-panel">
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">Temperature sensor</p>
                    <h2>Water temperature</h2>
                  </div>
                  <Badge tone="neutral">°C</Badge>
                </div>
                <MonitorTrendChart field="temperature" readings={readings} />
              </section>
              <section
                aria-labelledby="monitor-records-title"
                className="app-panel"
              >
                <div className="panel-heading">
                  <div>
                    <p className="eyebrow">Provenance</p>
                    <h2 id="monitor-records-title">Recent records</h2>
                  </div>
                </div>
                <div className="table-scroll">
                  <table className="app-table">
                    <thead>
                      <tr>
                        <th>Received at</th>
                        <th>Sampled at</th>
                        <th>Temperature</th>
                        <th>Probe response</th>
                        <th>Source</th>
                      </tr>
                    </thead>
                    <tbody>
                      {readings.slice(0, 30).map((reading) => (
                        <tr key={reading.id}>
                          <td>{formatDate(reading.received_at_utc)}</td>
                          <td>{formatDate(reading.sampled_at_utc)}</td>
                          <td>
                            {reading.temperature_valid &&
                            reading.water_temp_c !== null
                              ? `${Number(reading.water_temp_c).toFixed(2)} °C`
                              : "Invalid / unavailable"}
                          </td>
                          <td>
                            {Number(reading.tds_probe_voltage_mv).toFixed(0)} mV
                          </td>
                          <td>
                            <SourcePill source={reading.source} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
              <p className="data-integrity-note">
                Live events use an in-process bounded queue and are not a
                durable message stream. After reconnect, the REST history is
                refreshed. Any delivery gap during disconnection should be
                checked against stored readings.
              </p>
            </>
          )}
        </>
      )}
    </div>
  );
}
