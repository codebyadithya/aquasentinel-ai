import { useMemo, useState } from "react";
import { Minus, Plus, RotateCcw } from "lucide-react";
import type { Reading } from "../../services/api";

type Point = { reading: Reading; timestamp: number; value: number | null };
type Field = "temperature" | "voltage";

const CHART = { left: 58, right: 698, top: 28, bottom: 166 };

function formatTime(timestamp: number, includeDate = false) {
  return new Intl.DateTimeFormat(undefined, {
    ...(includeDate ? { month: "short", day: "numeric" } : {}),
    hour: "2-digit",
    minute: "2-digit",
    ...(includeDate ? { second: "2-digit" } : {}),
  }).format(new Date(timestamp));
}

function makeSegments(
  points: Point[],
  x: (time: number) => number,
  y: (value: number) => number,
) {
  const segments: Point[][] = [];
  for (const point of points) {
    if (point.value === null || !Number.isFinite(point.value)) {
      if (segments.at(-1)?.length) segments.push([]);
      continue;
    }
    if (!segments.length) segments.push([]);
    segments.at(-1)!.push(point);
  }
  return segments
    .filter((segment) => segment.length > 0)
    .map((segment) => {
      const line = segment
        .map(
          (point, index) =>
            `${index === 0 ? "M" : "L"}${x(point.timestamp)},${y(point.value!)}`,
        )
        .join(" ");
      const area = `${line} L${x(segment.at(-1)!.timestamp)},${CHART.bottom} L${x(segment[0]!.timestamp)},${CHART.bottom} Z`;
      return { segment, line, area };
    });
}

export function MonitorTrendChart({
  readings,
  field,
}: {
  readings: Reading[];
  field: Field;
}) {
  const [range, setRange] = useState<[number, number] | null>(null);
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const points = useMemo<Point[]>(
    () =>
      [...readings]
        .sort(
          (a, b) =>
            Date.parse(a.received_at_utc) - Date.parse(b.received_at_utc),
        )
        .map((reading) => ({
          reading,
          timestamp: Date.parse(reading.received_at_utc),
          value:
            field === "voltage"
              ? Number.isFinite(reading.tds_probe_voltage_mv)
                ? reading.tds_probe_voltage_mv
                : null
              : reading.temperature_valid &&
                  reading.water_temp_c !== null &&
                  Number.isFinite(reading.water_temp_c)
                ? reading.water_temp_c
                : null,
        })),
    [field, readings],
  );
  const observed = points.filter(
    (point): point is Point & { value: number } => point.value !== null,
  );
  const initialRange: [number, number] = [0, Math.max(points.length - 1, 0)];
  const visibleRange =
    range && points.length
      ? ([
          Math.min(range[0], points.length - 1),
          Math.min(range[1], points.length - 1),
        ] as [number, number])
      : initialRange;
  const visiblePoints = points.slice(visibleRange[0], visibleRange[1] + 1);
  const visibleObserved = visiblePoints.filter(
    (point): point is Point & { value: number } => point.value !== null,
  );
  const minTime = visiblePoints[0]?.timestamp ?? 0;
  const maxTime = visiblePoints.at(-1)?.timestamp ?? 0;
  const values = visibleObserved.map((point) => point.value);
  const minValue = values.length ? Math.min(...values) : 0;
  const maxValue = values.length ? Math.max(...values) : 1;
  const padding =
    (maxValue - minValue) * 0.14 || Math.max(Math.abs(maxValue) * 0.08, 1);
  const x = (time: number) =>
    CHART.left +
    (maxTime === minTime ? 0.5 : (time - minTime) / (maxTime - minTime)) *
      (CHART.right - CHART.left);
  const y = (value: number) =>
    CHART.bottom -
    ((value - (minValue - padding)) / (maxValue - minValue + padding * 2)) *
      (CHART.bottom - CHART.top);
  const segments = makeSegments(visiblePoints, x, y);
  const selected = visiblePoints.find(
    (point) => point.reading.id === hoveredId && point.value !== null,
  );
  const unit = field === "voltage" ? "mV" : "°C";
  const label =
    field === "voltage" ? "TDS probe response" : "Water temperature";
  const color = field === "voltage" ? "#168f91" : "#3674a7";
  const gradientId = `reading-area-${field}`;
  const zoom = (direction: "in" | "out") => {
    if (points.length < 2) return;
    const [start, end] = visibleRange;
    const span = end - start + 1;
    const nextSpan =
      direction === "in"
        ? Math.max(2, Math.ceil(span * 0.72))
        : Math.min(points.length, Math.ceil(span / 0.72));
    const center = (start + end) / 2;
    const nextStart = Math.max(
      0,
      Math.min(
        points.length - nextSpan,
        Math.round(center - (nextSpan - 1) / 2),
      ),
    );
    setRange(
      nextSpan >= points.length ? null : [nextStart, nextStart + nextSpan - 1],
    );
    setHoveredId(null);
  };

  if (!points.length || !observed.length)
    return (
      <div className="chart-empty">No valid observations in this period.</div>
    );

  return (
    <div
      className={`monitor-chart reading-chart-wrap reading-chart-wrap--${field}`}
    >
      <div className="reading-chart-tools" aria-label="Chart zoom controls">
        <span>{visibleObserved.length} observations shown</span>
        <div>
          <button
            aria-label={`Zoom in ${label}`}
            disabled={visibleRange[1] - visibleRange[0] < 2}
            onClick={() => zoom("in")}
            type="button"
          >
            <Plus size={14} />
          </button>
          <button
            aria-label={`Zoom out ${label}`}
            disabled={
              visibleRange[0] === 0 && visibleRange[1] === points.length - 1
            }
            onClick={() => zoom("out")}
            type="button"
          >
            <Minus size={14} />
          </button>
          <button
            aria-label={`Reset zoom ${label}`}
            disabled={!range}
            onClick={() => {
              setRange(null);
              setHoveredId(null);
            }}
            type="button"
          >
            <RotateCcw size={13} />
          </button>
        </div>
      </div>
      <div className="reading-chart-plot">
        <svg
          aria-label={`${label} over time, ${visibleObserved.length} recorded observations, units ${unit}. Hover or focus a point for its exact received time and value.`}
          className="reading-chart"
          role="group"
          viewBox="0 0 720 210"
        >
          <defs>
            <linearGradient id={gradientId} x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity="0.2" />
              <stop offset="100%" stopColor={color} stopOpacity="0.015" />
            </linearGradient>
          </defs>
          {[0, 1, 2, 3].map((step) => {
            const yPos = CHART.top + step * ((CHART.bottom - CHART.top) / 3);
            const value =
              maxValue +
              padding -
              step * ((maxValue - minValue + padding * 2) / 3);
            return (
              <g key={step}>
                <line
                  className="chart-grid"
                  x1={CHART.left}
                  x2={CHART.right}
                  y1={yPos}
                  y2={yPos}
                />
                <text
                  className="chart-value-label"
                  textAnchor="end"
                  x={CHART.left - 10}
                  y={yPos + 4}
                >
                  {value.toFixed(field === "temperature" ? 1 : 0)}
                </text>
              </g>
            );
          })}
          {segments.map(({ area, line }, index) => (
            <g key={`${field}-segment-${index}`}>
              <path
                className="chart-area"
                d={area}
                fill={`url(#${gradientId})`}
              />
              <path
                className="chart-series-line"
                d={line}
                style={{ stroke: color }}
                pathLength="1"
              />
            </g>
          ))}
          {selected && (
            <line
              className="chart-crosshair"
              x1={x(selected.timestamp)}
              x2={x(selected.timestamp)}
              y1={CHART.top}
              y2={CHART.bottom}
            />
          )}
          {visiblePoints.map(({ reading, timestamp, value }) =>
            value === null ? null : (
              <circle
                aria-label={`${formatTime(timestamp, true)}, ${value.toFixed(field === "temperature" ? 2 : 0)} ${unit}, ${reading.source.replaceAll("_", " ")}`}
                className={`chart-dot chart-dot--${reading.source}${selected?.reading.id === reading.id ? " chart-dot--active" : ""}`}
                cx={x(timestamp)}
                cy={y(value)}
                key={reading.id}
                onBlur={() => setHoveredId(null)}
                onFocus={() => setHoveredId(reading.id)}
                onMouseEnter={() => setHoveredId(reading.id)}
                onMouseLeave={() => setHoveredId(null)}
                r={selected?.reading.id === reading.id ? 5.5 : 3.8}
                tabIndex={0}
              />
            ),
          )}
          <text className="chart-axis-label" x={CHART.left} y="194">
            {formatTime(minTime)}
          </text>
          <text
            className="chart-axis-label"
            textAnchor="end"
            x={CHART.right}
            y="194"
          >
            {formatTime(maxTime)}
          </text>
          <text className="chart-unit-label" x={CHART.left} y="15">
            {unit}
          </text>
        </svg>
        {selected && (
          <div className="reading-chart-tooltip" role="status">
            <strong>
              {selected.value!.toFixed(field === "temperature" ? 2 : 0)} {unit}
            </strong>
            <span>{formatTime(selected.timestamp, true)}</span>
            <small>{selected.reading.source.replaceAll("_", " ")}</small>
          </div>
        )}
      </div>
      <p className="chart-note">
        Each point is a stored observation; gaps remain visible and values are
        not interpolated. Times use server receipt timestamps.
      </p>
    </div>
  );
}

/** Compact, non-interactive chart retained for dashboard and device summaries. */
export function ReadingDots({
  readings,
  field,
}: {
  readings: Reading[];
  field: Field;
}) {
  const series = readings
    .filter(
      (reading) =>
        field === "voltage" ||
        (reading.temperature_valid && reading.water_temp_c !== null),
    )
    .map((reading) => ({
      reading,
      value:
        field === "voltage"
          ? reading.tds_probe_voltage_mv
          : reading.water_temp_c!,
    }))
    .sort(
      (a, b) =>
        Date.parse(a.reading.received_at_utc) -
        Date.parse(b.reading.received_at_utc),
    );
  if (series.length === 0)
    return (
      <div className="chart-empty">No valid observations in this period.</div>
    );

  const values = series.map((point) => point.value);
  const minValue = Math.min(...values);
  const maxValue = Math.max(...values);
  const spread = maxValue - minValue || Math.max(Math.abs(maxValue) * 0.08, 1);
  const minTime = Date.parse(series[0]!.reading.received_at_utc);
  const maxTime = Date.parse(series.at(-1)!.reading.received_at_utc);
  const x = (time: number) =>
    42 +
    (maxTime === minTime ? 0.5 : (time - minTime) / (maxTime - minTime)) * 638;
  const y = (value: number) => 148 - ((value - minValue) / spread) * 118;
  const unit = field === "voltage" ? "mV" : "°C";
  const label =
    field === "voltage" ? "TDS probe response" : "Water temperature";

  return (
    <div className="reading-chart-wrap">
      <svg
        aria-label={`${label} over time, ${series.length} observed readings, units ${unit}. Each dot is a recorded observation.`}
        className="reading-chart"
        role="img"
        viewBox="0 0 720 190"
      >
        {[30, 69, 108, 148].map((line) => (
          <line
            className="chart-grid"
            key={line}
            x1="42"
            x2="680"
            y1={line}
            y2={line}
          />
        ))}
        {series.map(({ reading, value }) => (
          <circle
            className={`chart-dot chart-dot--${reading.source}`}
            cx={x(Date.parse(reading.received_at_utc))}
            cy={y(value)}
            key={reading.id}
            r="4.2"
          >
            <title>{`${new Date(reading.received_at_utc).toLocaleString()} · ${value.toFixed(2)} ${unit} · ${reading.source.replaceAll("_", " ")}`}</title>
          </circle>
        ))}
        <text className="chart-axis-label" x="42" y="178">
          {new Date(minTime).toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
          })}
        </text>
        <text className="chart-axis-label" textAnchor="end" x="680" y="178">
          {new Date(maxTime).toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
          })}
        </text>
        <text className="chart-unit-label" x="42" y="19">
          {unit}
        </text>
      </svg>
      <p className="chart-note">
        Dots represent stored observations. Gaps are left unfilled; values are
        not interpolated.
      </p>
    </div>
  );
}
