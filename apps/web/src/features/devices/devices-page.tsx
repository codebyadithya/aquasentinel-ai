import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, KeyRound, Plus, Radio, ShieldAlert } from "lucide-react";
import { Link } from "react-router-dom";
import { Button } from "../../components/ui/button";
import { Dialog } from "../../components/ui/dialog";
import { api, type ProvisionedDevice } from "../../services/api";
import { DEVICE_ID_PATTERN } from "./device-id";
import { useAuth } from "../auth/context";
import {
  EmptyPanel,
  LoadingBlock,
  PageHeading,
  QueryError,
  StatusPill,
} from "../app/components";
import { formatDate, formatAge } from "../app/date-format";

export function OneTimeToken({
  device,
  onDismiss,
}: {
  device: ProvisionedDevice;
  onDismiss: () => void;
}) {
  const [copied, setCopied] = useState(false);
  async function copy() {
    await navigator.clipboard.writeText(device.device_token);
    setCopied(true);
  }
  return (
    <div className="secret-panel">
      <p className="secret-warning">
        <ShieldAlert size={17} />
        This device token is shown once. Copy it into the local, ignored ESP32{" "}
        <code>secrets.h</code> file now. It cannot be retrieved later.
      </p>
      <label className="form-label" htmlFor="one-time-device-token">
        Device Bearer token
      </label>
      <div className="secret-copy-row">
        <input
          className="input secret-token"
          id="one-time-device-token"
          readOnly
          type="text"
          value={device.device_token}
          onFocus={(event) => event.target.select()}
        />
        <Button
          icon={<Copy size={15} />}
          onClick={() => void copy()}
          variant="secondary"
        >
          {copied ? "Copied" : "Copy"}
        </Button>
      </div>
      <p className="secret-device-id">
        Provisioned device: <strong>{device.device_id}</strong>
      </p>
      <Button onClick={onDismiss} variant="primary">
        I have saved this token
      </Button>
    </div>
  );
}

export function DevicesPage() {
  const { user } = useAuth();
  const admin = user?.role === "admin";
  const queryClient = useQueryClient();
  const devicesQuery = useQuery({
    queryKey: ["devices"],
    queryFn: api.devices,
  });
  const summaryQuery = useQuery({
    queryKey: ["dashboard", 24],
    queryFn: () => api.dashboard(24),
    enabled: admin || Boolean(user),
  });
  const stationsQuery = useQuery({
    queryKey: ["stations"],
    queryFn: api.stations,
    enabled: admin,
  });
  const [deviceId, setDeviceId] = useState("AQUASENTINEL_ESP32_01");
  const [deviceName, setDeviceName] = useState("");
  const [hardware, setHardware] = useState(
    "ESP32 DevKit V1 + TDS Meter V1.0 + DS18B20",
  );
  const [firmware, setFirmware] = useState("");
  const [source, setSource] = useState("demo_sample");
  const [secretDevice, setSecretDevice] = useState<ProvisionedDevice | null>(
    null,
  );
  const provision = useMutation({
    mutationFn: () =>
      api.provisionDevice({
        device_id: deviceId,
        device_name: deviceName || null,
        hardware_model: hardware || null,
        firmware_version: firmware || null,
        sample_source: source,
      }),
    onSuccess: async (created) => {
      setSecretDevice(created);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["devices"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      ]);
    },
  });
  const rotate = useMutation({
    mutationFn: api.rotateDeviceToken,
    onSuccess: async (created) => {
      setSecretDevice(created);
      await queryClient.invalidateQueries({ queryKey: ["devices"] });
    },
  });
  const revoke = useMutation({
    mutationFn: api.revokeDeviceToken,
    onSuccess: async () => {
      setSecretDevice(null);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["devices"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      ]);
    },
  });
  const assign = useMutation({
    mutationFn: ({ id, station }: { id: string; station: string }) =>
      api.updateDevice(id, { station_id: station || null }),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["devices"] }),
        queryClient.invalidateQueries({ queryKey: ["dashboard"] }),
      ]);
    },
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    provision.mutate();
  }
  if (devicesQuery.isPending)
    return <LoadingBlock label="Loading device registry" />;
  if (devicesQuery.isError)
    return (
      <QueryError
        message={devicesQuery.error.message}
        onRetry={() => void devicesQuery.refetch()}
      />
    );
  const statusById = new Map(
    summaryQuery.data?.devices.map((device) => [device.device_id, device]) ??
      [],
  );

  return (
    <div className="app-page">
      <PageHeading
        eyebrow="Device registry"
        title="Connected hardware"
        description="Device identity, connectivity freshness and station assignment from the API registry."
        action={
          admin ? (
            <a className="button button--primary" href="#provision-device">
              <Plus size={16} />
              Provision device
            </a>
          ) : undefined
        }
      />
      {admin && secretDevice && (
        <Dialog
          description="Store this token in the device's ignored local secrets file. The server retains only its hash."
          title="Device token issued once"
          trigger={
            <Button icon={<KeyRound size={15} />} variant="secondary">
              View one-time token for {secretDevice.device_id}
            </Button>
          }
        >
          <OneTimeToken
            device={secretDevice}
            onDismiss={() => setSecretDevice(null)}
          />
        </Dialog>
      )}
      {(provision.isError ||
        rotate.isError ||
        revoke.isError ||
        assign.isError) && (
        <p className="form-error" role="alert">
          {
            (provision.error || rotate.error || revoke.error || assign.error)
              ?.message
          }
        </p>
      )}
      {devicesQuery.data.length === 0 ? (
        <EmptyPanel
          title="No devices registered"
          description="Provision a device to create its identity and issue an individual one-time authentication token."
        />
      ) : (
        <section className="app-panel devices-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Registry</p>
              <h2>Devices and health</h2>
            </div>
            <span className="panel-count">
              {devicesQuery.data.length} registered
            </span>
          </div>
          <div className="table-scroll">
            <table className="app-table devices-table">
              <thead>
                <tr>
                  <th>Device</th>
                  <th>Connectivity</th>
                  <th>Last contact</th>
                  <th>Firmware</th>
                  <th>Station</th>
                  {admin && <th>Actions</th>}
                </tr>
              </thead>
              <tbody>
                {devicesQuery.data.map((device) => {
                  const health = statusById.get(device.device_id);
                  return (
                    <tr key={device.id}>
                      <td>
                        <Link
                          className="table-device"
                          to={`/app/devices/${encodeURIComponent(device.device_id)}`}
                        >
                          <strong>
                            {device.device_name || device.device_id}
                          </strong>
                          <small>{device.device_id}</small>
                          <small>
                            {device.hardware_model ||
                              "Hardware model not reported"}
                          </small>
                        </Link>
                      </td>
                      <td>
                        <StatusPill
                          status={
                            health?.status ??
                            (device.status === "disabled"
                              ? "disabled"
                              : "never_connected")
                          }
                        />
                      </td>
                      <td>
                        {formatAge(health?.seconds_since_contact ?? null)}
                        <small className="table-subline">
                          {formatDate(device.last_seen_at)}
                        </small>
                      </td>
                      <td>{device.firmware_version || "Not reported"}</td>
                      <td>
                        {admin ? (
                          <label
                            className="visually-hidden"
                            htmlFor={`station-${device.id}`}
                          >
                            Station assignment for {device.device_id}
                          </label>
                        ) : null}
                        {admin && stationsQuery.data ? (
                          <select
                            className="station-select"
                            id={`station-${device.id}`}
                            onChange={(event) =>
                              assign.mutate({
                                id: device.device_id,
                                station: event.target.value,
                              })
                            }
                            value={device.station_id ?? ""}
                          >
                            <option value="">Unassigned</option>
                            {stationsQuery.data.map((station) => (
                              <option key={station.id} value={station.id}>
                                {station.station_code} · {station.name}
                              </option>
                            ))}
                          </select>
                        ) : (
                          <span>
                            {device.station_id
                              ? "Assigned"
                              : "Unlocated / unassigned"}
                          </span>
                        )}
                      </td>
                      {admin && (
                        <td>
                          <div className="table-actions">
                            <Button
                              disabled={rotate.isPending}
                              onClick={() => rotate.mutate(device.device_id)}
                              variant="quiet"
                            >
                              Rotate token
                            </Button>
                            <Button
                              disabled={revoke.isPending}
                              onClick={() => {
                                if (
                                  window.confirm(
                                    `Revoke the active token for ${device.device_id}?`,
                                  )
                                )
                                  revoke.mutate(device.device_id);
                              }}
                              variant="quiet"
                            >
                              Revoke
                            </Button>
                          </div>
                        </td>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <p className="data-integrity-note">
            A device with no station assignment has no verified location. Health
            state is derived from authenticated contact time; registration alone
            does not mean a device is online.
          </p>
        </section>
      )}
      {admin && (
        <section className="app-panel provision-panel" id="provision-device">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">Administrator action</p>
              <h2>Provision a device</h2>
            </div>
          </div>
          <form className="device-form" onSubmit={submit}>
            <div>
              <label className="form-label" htmlFor="device-id">
                External device ID
              </label>
              <input
                className="input"
                id="device-id"
                maxLength={128}
                onChange={(event) => setDeviceId(event.target.value)}
                pattern={DEVICE_ID_PATTERN}
                required
                value={deviceId}
              />
            </div>
            <div>
              <label className="form-label" htmlFor="device-name">
                Device name
              </label>
              <input
                className="input"
                id="device-name"
                onChange={(event) => setDeviceName(event.target.value)}
                value={deviceName}
              />
            </div>
            <div>
              <label className="form-label" htmlFor="hardware-model">
                Hardware model
              </label>
              <input
                className="input"
                id="hardware-model"
                onChange={(event) => setHardware(event.target.value)}
                value={hardware}
              />
            </div>
            <div>
              <label className="form-label" htmlFor="firmware-version">
                Firmware version
              </label>
              <input
                className="input"
                id="firmware-version"
                onChange={(event) => setFirmware(event.target.value)}
                value={firmware}
              />
            </div>
            <div>
              <label className="form-label" htmlFor="sample-source">
                Sample classification
              </label>
              <select
                className="input"
                id="sample-source"
                onChange={(event) => setSource(event.target.value)}
                value={source}
              >
                <option value="demo_sample">Demonstration sample</option>
                <option value="field_sample">Field sample</option>
                <option value="laboratory_sample">Laboratory sample</option>
                <option value="simulated">Simulated</option>
              </select>
            </div>
            <div className="device-form__submit">
              <Button
                disabled={provision.isPending}
                icon={<Radio size={16} />}
                type="submit"
              >
                {provision.isPending
                  ? "Provisioning…"
                  : "Provision and issue token"}
              </Button>
            </div>
          </form>
          <p className="data-integrity-note">
            A new device starts without a monitoring-station assignment. Select
            a station only when its association is verified.
          </p>
        </section>
      )}
    </div>
  );
}
