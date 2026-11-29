import type { ReactNode } from "react";
import { Badge } from "./badge";

export function Skeleton({ className = "" }: { className?: string }) {
  return <span aria-hidden="true" className={`skeleton ${className}`} />;
}

export function EmptyState({
  icon,
  title,
  description,
}: {
  icon: ReactNode;
  title: string;
  description: string;
}) {
  return (
    <div className="empty-state">
      <div className="empty-state__icon" aria-hidden="true">
        {icon}
      </div>
      <Badge tone="neutral">Empty state pattern</Badge>
      <h3>{title}</h3>
      <p>{description}</p>
    </div>
  );
}

export function Toast({
  message,
  visible,
}: {
  message: string;
  visible: boolean;
}) {
  if (!visible) return null;
  return (
    <div aria-live="polite" className="toast" role="status">
      <span aria-hidden="true" className="toast__check">
        ✓
      </span>
      {message}
    </div>
  );
}
