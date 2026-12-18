import type { ReactNode } from "react";

import type { Severity, TripStatus } from "../api/types";
import { STATUS_LABEL, humanize } from "../lib/format";

export function StatusBadge({ status }: { status: TripStatus }) {
  return <span className={`badge status-${status}`}>{STATUS_LABEL[status]}</span>;
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  return <span className={`badge severity-${severity}`}>{humanize(severity)}</span>;
}

export function Panel({
  title,
  actions,
  children,
}: {
  title: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="panel">
      <header className="panel-header">
        <h2>{title}</h2>
        {actions && <div className="panel-actions">{actions}</div>}
      </header>
      {children}
    </section>
  );
}

export function ErrorBanner({ message, onClose }: { message: string | null; onClose?: () => void }) {
  if (!message) return null;
  return (
    <div className="banner" role="alert">
      <span>{message}</span>
      {onClose && (
        <button className="link" onClick={onClose}>
          Dismiss
        </button>
      )}
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="empty">{children}</p>;
}

export function Count({ value, tone = "alert" }: { value: number; tone?: "alert" | "neutral" }) {
  return value > 0 ? <span className={`count ${tone}`}>{value}</span> : null;
}
