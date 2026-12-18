import type { ReactNode } from "react";

import { type TripRow, pickupFor } from "../lib/directory";
import { DIRECTION_LABEL, STATUS_LABEL, scheduleTime } from "../lib/format";
import { liveState } from "../lib/live";

interface Props {
  row: TripRow;
  now: number;
  selected?: boolean;
  onSelect?: (tripId: number) => void;
  /** Extra line under the route, e.g. the pickup for employees. */
  subtitle?: string;
  /** Hide the route name when the slot sits in a tray named after it. */
  showRoute?: boolean;
  /** Extra controls under the slot (only for non-clickable slots). */
  footer?: ReactNode;
  exceptionCount?: number;
}

/** One trip as a status slot: colour stripe, live timer, countdown bar. */
export function TripSlot({
  row,
  now,
  selected,
  onSelect,
  subtitle,
  showRoute = true,
  footer,
  exceptionCount = 0,
}: Props) {
  const live = liveState(row, now);
  const { trip, schedule, route, cab, driver } = row;
  const content = (
    <>
      <div className="slot-top">
        <span className="slot-time mono">{scheduleTime(schedule.scheduled_departure)}</span>
        <span className={`slot-status tone-${live.tone}`}>{STATUS_LABEL[trip.status]}</span>
      </div>
      <div className="slot-route">
        {showRoute ? route.name : `From ${pickupFor(route, schedule.direction).name}`}
      </div>
      <div className="slot-sub">{subtitle ?? DIRECTION_LABEL[schedule.direction]}</div>
      <div className="slot-meta">
        <span>{cab?.display_name ?? "—"}</span>
        <span>{driver?.name ?? "—"}</span>
      </div>
      <div className={`slot-live tone-${live.tone}`}>
        <span className="pulse" aria-hidden />
        {live.text}
        {exceptionCount > 0 && (
          <span className="slot-flag" title={`${exceptionCount} exception(s)`}>
            ⚑ {exceptionCount}
          </span>
        )}
      </div>
      {footer && <div className="slot-footer">{footer}</div>}
      {live.progress !== null && (
        <div className={`slot-bar tone-${live.tone}`} aria-hidden>
          <span style={{ width: `${Math.round(live.progress * 100)}%` }} />
        </div>
      )}
    </>
  );

  const className = `slot state-${trip.status} tone-edge-${live.tone} ${selected ? "selected" : ""}`;
  return onSelect ? (
    <button className={className} onClick={() => onSelect(trip.id)} aria-pressed={selected}>
      {content}
    </button>
  ) : (
    <div className={className}>{content}</div>
  );
}
