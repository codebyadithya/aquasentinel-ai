import type { HTMLAttributes } from "react";

export type BadgeTone = "brand" | "success" | "warning" | "danger" | "neutral";

export function Badge({
  tone = "neutral",
  className = "",
  ...props
}: HTMLAttributes<HTMLSpanElement> & { tone?: BadgeTone }) {
  return <span className={`badge badge--${tone} ${className}`} {...props} />;
}

export function StatusBadge({
  label,
  tone = "neutral",
}: {
  label: string;
  tone?: BadgeTone;
}) {
  return (
    <Badge className="status-badge" tone={tone}>
      <span aria-hidden="true" className="status-badge__dot" />
      {label}
    </Badge>
  );
}
