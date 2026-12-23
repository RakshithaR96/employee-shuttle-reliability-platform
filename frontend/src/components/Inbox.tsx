import { useState } from "react";

import { api } from "../api/client";
import type { Notification } from "../api/types";
import { clock, humanize } from "../lib/format";
import { Count, Empty, ErrorBanner, Panel } from "./ui";

interface Props {
  title?: string;
  notifications: Notification[] | null;
  onChange: () => void;
  /** Render without its own panel (inside a tabbed panel). */
  embedded?: boolean;
}

/** A notification inbox (HR's shared one or one employee's). */
export function Inbox({ title = "Notifications", notifications, onChange, embedded = false }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [unreadOnly, setUnreadOnly] = useState(false);

  const unread = notifications?.filter((n) => n.read_at === null) ?? [];
  const shown = unreadOnly ? unread : (notifications ?? []);

  async function markRead(ids: number[]) {
    try {
      await Promise.all(ids.map((id) => api.markRead(id)));
      onChange();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  const actions = (
    <>
      <label className="toggle">
        <input type="checkbox" checked={unreadOnly} onChange={(e) => setUnreadOnly(e.target.checked)} />
        Unread only
      </label>
      <button
        className="secondary"
        disabled={unread.length === 0}
        onClick={() => markRead(unread.map((n) => n.id))}
      >
        Mark all read
      </button>
    </>
  );

  const list = (
    <>
      <ErrorBanner message={error} onClose={() => setError(null)} />
      {notifications === null ? (
        <Empty>Loading…</Empty>
      ) : shown.length === 0 ? (
        <Empty>{unreadOnly ? "Nothing unread." : "No notifications yet."}</Empty>
      ) : (
        <ul className="feed" tabIndex={0} aria-label="Notifications">
          {shown.map((n) => (
            <li key={n.id} className={n.read_at ? "read" : "unread"}>
              <div className="feed-meta">
                <span className="kind">{humanize(n.kind)}</span>
                <time>{clock(n.created_at)}</time>
              </div>
              <p>{n.message}</p>
              {!n.read_at && (
                <button className="link" onClick={() => markRead([n.id])}>
                  Mark read
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );

  if (embedded) {
    return (
      <>
        <div className="panel-actions">{actions}</div>
        {list}
      </>
    );
  }

  return (
    <Panel
      title={
        <>
          {title} <Count value={unread.length} />
        </>
      }
      actions={actions}
    >
      {list}
    </Panel>
  );
}
