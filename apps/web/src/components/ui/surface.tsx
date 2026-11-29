import type { HTMLAttributes, ReactNode } from "react";

export function Surface({
  children,
  className = "",
  ...props
}: HTMLAttributes<HTMLElement> & { children: ReactNode }) {
  return (
    <section className={`surface ${className}`} {...props}>
      {children}
    </section>
  );
}

export function SectionHeading({
  eyebrow,
  title,
  description,
  action,
  light = false,
  id,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: ReactNode;
  light?: boolean;
  id?: string;
}) {
  return (
    <div className={`section-heading ${light ? "section-heading--light" : ""}`}>
      <div>
        {eyebrow && <p className="eyebrow">{eyebrow}</p>}
        <h2 id={id}>{title}</h2>
        {description && (
          <p className="section-heading__description">{description}</p>
        )}
      </div>
      {action}
    </div>
  );
}

export function PageContainer({
  children,
  className = "",
}: {
  children: ReactNode;
  className?: string;
}) {
  return <div className={`page-container ${className}`}>{children}</div>;
}

export function Separator({ className = "" }: { className?: string }) {
  return <hr aria-hidden="true" className={`separator ${className}`} />;
}
