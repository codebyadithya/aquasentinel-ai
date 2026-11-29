import type { ReactNode } from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { Button } from "../../components/ui/button";
import { Badge, StatusBadge } from "../../components/ui/badge";

export function PageHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="app-page-heading">
      <div>
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function MetricCard({
  label,
  value,
  note,
  icon,
}: {
  label: string;
  value: string | number;
  note: string;
  icon: ReactNode;
}) {
  return (
    <article className="metric-card">
      <div className="metric-card__top">
        <span>{label}</span>
        <span className="metric-card__icon">{icon}</span>
      </div>
      <strong>{value}</strong>
      <small>{note}</small>
    </article>
  );
}

export function StatusPill({ status }: { status: string }) {
  const tone =
    status === "online"
      ? "success"
      : ["stale", "never_connected"].includes(status)
        ? "warning"
        : status === "disabled" || status === "inactive"
          ? "neutral"
          : "danger";
  const label = status.replaceAll("_", " ");
  return <StatusBadge label={label} tone={tone} />;
}

export function SourcePill({ source }: { source: string }) {
  const label = source.replaceAll("_", " ");
  return (
    <Badge
      tone={
        source === "field_sample"
          ? "success"
          : source === "demo_sample"
            ? "warning"
            : "neutral"
      }
    >
      {label}
    </Badge>
  );
}

export function QueryError({
  message,
  onRetry,
}: {
  message: string;
  onRetry: () => void;
}) {
  return (
    <div className="query-error" role="alert">
      <AlertTriangle aria-hidden="true" size={18} />
      <div>
        <strong>Could not load this information</strong>
        <p>{message}</p>
      </div>
      <Button
        icon={<RefreshCw size={15} />}
        onClick={onRetry}
        variant="secondary"
      >
        Retry
      </Button>
    </div>
  );
}

export function LoadingBlock({
  label = "Loading current records",
}: {
  label?: string;
}) {
  return (
    <div aria-label={label} className="app-loading" role="status">
      <span />
      <span />
      <span />
    </div>
  );
}

export function EmptyPanel({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <section className="app-empty">
      <span className="app-empty__mark">
        <AlertTriangle aria-hidden="true" size={19} />
      </span>
      <h2>{title}</h2>
      <p>{description}</p>
      {action}
    </section>
  );
}
