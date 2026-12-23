import { useState } from "react";

import { api } from "../api/client";
import type { DayMetrics, GroupMetrics, Metrics } from "../api/types";
import { BarChart, LineChart } from "../components/charts";
import { DownloadIcon } from "../components/icons";
import { Empty, ErrorBanner, Panel } from "../components/ui";
import { serviceToday } from "../lib/format";
import { downloadCsv } from "../lib/report";
import { useResource } from "../lib/useResource";

const PRESETS = [7, 14, 28, 90] as const;

function addDays(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

const pct = (v: number | null) => (v === null ? "—" : `${v}%`);
const mins = (v: number | null) => (v === null ? "—" : `${v} min`);

type Status = "ok" | "warn" | "bad";
const STATUS_TEXT: Record<Status, string> = { ok: "On target", warn: "Watch", bad: "Off target" };
const STATUS_ICON: Record<Status, string> = { ok: "✓", warn: "!", bad: "✕" };

/** Targets for the headline metrics; higher or lower is better as noted. */
const TARGETS = {
  on_time_arrival_pct: { ok: 90, warn: 75, higherIsBetter: true, label: "Target ≥ 90%" },
  on_time_departure_pct: { ok: 90, warn: 75, higherIsBetter: true, label: "Target ≥ 90%" },
  missed_pct: { ok: 2, warn: 5, higherIsBetter: false, label: "Target ≤ 2%" },
  avg_delay_minutes: { ok: 2, warn: 5, higherIsBetter: false, label: "Target ≤ 2 min" },
  checkin_compliance_pct: { ok: 90, warn: 75, higherIsBetter: true, label: "Target ≥ 90%" },
} as const;

type Targeted = keyof typeof TARGETS;

function status(key: Targeted, value: number | null): Status | null {
  if (value === null) return null;
  const t = TARGETS[key];
  if (t.higherIsBetter) return value >= t.ok ? "ok" : value >= t.warn ? "warn" : "bad";
  return value <= t.ok ? "ok" : value <= t.warn ? "warn" : "bad";
}

const COLUMNS: { key: keyof Metrics; label: string; format: (m: Metrics) => string; targeted?: Targeted }[] = [
  { key: "operated", label: "Trips run", format: (m) => String(m.operated) },
  { key: "on_time_arrival_pct", label: "On-time arrival", format: (m) => pct(m.on_time_arrival_pct), targeted: "on_time_arrival_pct" },
  { key: "on_time_departure_pct", label: "On-time departure", format: (m) => pct(m.on_time_departure_pct), targeted: "on_time_departure_pct" },
  { key: "missed_pct", label: "Missed", format: (m) => `${pct(m.missed_pct)} (${m.missed})`, targeted: "missed_pct" },
  { key: "avg_delay_minutes", label: "Avg delay", format: (m) => mins(m.avg_delay_minutes), targeted: "avg_delay_minutes" },
  { key: "checkin_compliance_pct", label: "Check-in on time", format: (m) => pct(m.checkin_compliance_pct), targeted: "checkin_compliance_pct" },
  { key: "early_departure_attempts", label: "Early departures", format: (m) => String(m.early_departure_attempts) },
  { key: "incidents", label: "Rider reports", format: (m) => `${m.incidents}${m.open_incidents ? ` (${m.open_incidents} open)` : ""}` },
  { key: "cancelled", label: "Cancelled", format: (m) => String(m.cancelled) },
];

export function AnalyticsView() {
  // Completed days only by default: today's trips are still running.
  const yesterday = addDays(serviceToday(), -1);
  const [end, setEnd] = useState(yesterday);
  const [start, setStart] = useState(addDays(yesterday, -27));
  const [showDaily, setShowDaily] = useState(false);

  const report = useResource(() => api.analytics(start, end), `${start}:${end}`);
  const data = report.data;
  const days = (end > start ? Math.round((Date.parse(end) - Date.parse(start)) / 86_400_000) : 0) + 1;

  function preset(n: number) {
    setEnd(yesterday);
    setStart(addDays(yesterday, -(n - 1)));
  }

  function exportCsv() {
    if (!data) return;
    const header = ["Group", "Name", "Trips", ...COLUMNS.map((c) => c.label)];
    const row = (group: string, name: string, m: Metrics) => [group, name, m.trips, ...COLUMNS.map((c) => c.format(m))];
    downloadCsv(`shuttle-analytics-${start}-to-${end}.csv`, header, [
      row("All", `${start} to ${end}`, data.summary),
      ...data.by_route.map((g) => row("Route", g.name, g)),
      ...data.by_driver.map((g) => row("Driver", g.name, g)),
      ...data.daily.map((d) => row("Day", d.date, d)),
    ]);
  }

  const s = data?.summary;

  return (
    <div className="view">
      <div className="page-head">
        <div>
          <h1>Reliability analytics</h1>
          <p className="muted small">
            {start} to {end} · rates are over trips that ran (cancelled trips excluded)
          </p>
        </div>
        <div className="toolbar-actions">
          <div className="segmented" role="group" aria-label="Date range">
            {PRESETS.map((n) => (
              <button
                key={n}
                className={days === n && end === yesterday ? "on" : undefined}
                aria-pressed={days === n && end === yesterday}
                onClick={() => preset(n)}
              >
                {n} days
              </button>
            ))}
          </div>
          <input type="date" aria-label="From" value={start} max={end} onChange={(e) => e.target.value && setStart(e.target.value)} />
          <input type="date" aria-label="To" value={end} min={start} onChange={(e) => e.target.value && setEnd(e.target.value)} />
          <button className="secondary" disabled={!data} onClick={exportCsv}>
            <DownloadIcon /> CSV
          </button>
        </div>
      </div>

      <ErrorBanner message={report.error} />

      {!data ? (
        !report.error && <Empty>Loading…</Empty>
      ) : s && s.trips === 0 ? (
        <Empty>
          No trips in this range. For demo history, run <code>python scripts/simulate_history.py</code> in backend/.
        </Empty>
      ) : (
        s && (
          <>
            <div className="tiles">
              <Kpi label="On-time arrivals" value={pct(s.on_time_arrival_pct)} metric="on_time_arrival_pct" raw={s.on_time_arrival_pct} />
              <Kpi label="On-time departures" value={pct(s.on_time_departure_pct)} metric="on_time_departure_pct" raw={s.on_time_departure_pct} />
              <Kpi label="Missed pickups" value={pct(s.missed_pct)} metric="missed_pct" raw={s.missed_pct} sub={`${s.missed} of ${s.operated} trips`} />
              <Kpi label="Average delay" value={mins(s.avg_delay_minutes)} metric="avg_delay_minutes" raw={s.avg_delay_minutes} />
              <Kpi label="Driver check-in on time" value={pct(s.checkin_compliance_pct)} metric="checkin_compliance_pct" raw={s.checkin_compliance_pct} />
              <div className="tile">
                <span className="tile-value">{s.incidents}</span>
                <span className="tile-label">Rider reports</span>
                <span className="tile-sub">
                  {s.open_incidents} open · {s.early_departure_attempts} early departure attempt(s)
                </span>
              </div>
            </div>

            <div className="chart-grid">
              <Panel title="On-time arrivals by day">
                <p className="chart-caption">Dashed line: 90% target · gaps are days without service</p>
                <LineChart
                  label="On-time arrival percentage by day"
                  points={data.daily.map((d) => ({
                    label: d.date,
                    value: d.on_time_arrival_pct,
                    detail: d.operated ? `${d.operated} trip(s) ran` : undefined,
                  }))}
                  format={(v) => `${Math.round(v)}%`}
                  target={90}
                />
              </Panel>
              <Panel title="Missed pickups by day">
                <p className="chart-caption">Trips the reliability checks marked missed</p>
                <BarChart
                  label="Missed pickups by day"
                  points={data.daily.map((d) => ({
                    label: d.date,
                    value: d.operated ? d.missed : null,
                    detail: d.operated ? `of ${d.operated} trip(s)` : undefined,
                  }))}
                  format={(v) => String(Math.round(v))}
                />
              </Panel>
            </div>

            <GroupTable title="By route" groups={data.by_route} />
            <GroupTable title="By driver" groups={data.by_driver} />

            <Panel
              title="By day"
              actions={
                <button className="secondary" onClick={() => setShowDaily((v) => !v)} aria-expanded={showDaily}>
                  {showDaily ? "Hide table" : "Show table"}
                </button>
              }
            >
              {showDaily && <DailyTable days={data.daily} />}
            </Panel>
          </>
        )
      )}
    </div>
  );
}

function Kpi({
  label,
  value,
  metric,
  raw,
  sub,
}: {
  label: string;
  value: string;
  metric: Targeted;
  raw: number | null;
  sub?: string;
}) {
  const st = status(metric, raw);
  return (
    <div className={`tile ${st ? `status-edge-${st}` : ""}`}>
      <span className="tile-value">{value}</span>
      <span className="tile-label">{label}</span>
      <span className="tile-sub">
        {st && (
          <span className={`status-pill status-${st}`}>
            <span aria-hidden>{STATUS_ICON[st]}</span> {STATUS_TEXT[st]}
          </span>
        )}{" "}
        {sub ?? TARGETS[metric].label}
      </span>
    </div>
  );
}

function GroupTable({ title, groups }: { title: string; groups: GroupMetrics[] }) {
  const [sortKey, setSortKey] = useState<keyof Metrics | "name">("name");
  const [desc, setDesc] = useState(false);

  const sorted = [...groups].sort((a, b) => {
    const av = a[sortKey];
    const bv = b[sortKey];
    if (av === bv) return 0;
    if (av === null) return 1; // no data sorts last either way
    if (bv === null) return -1;
    const cmp = av < bv ? -1 : 1;
    return desc ? -cmp : cmp;
  });

  function sortBy(key: keyof Metrics | "name") {
    if (key === sortKey) setDesc((d) => !d);
    else {
      setSortKey(key);
      setDesc(key !== "name");
    }
  }

  const arrow = (key: string) => (key === sortKey ? (desc ? " ↓" : " ↑") : "");

  return (
    <Panel title={title}>
      {groups.length === 0 ? (
        <Empty>No trips.</Empty>
      ) : (
        <div className="table-wrap">
          <table className="metrics">
            <thead>
              <tr>
                <th aria-sort={sortKey === "name" ? (desc ? "descending" : "ascending") : "none"}>
                  <button className="th-sort" onClick={() => sortBy("name")}>
                    Name{arrow("name")}
                  </button>
                </th>
                {COLUMNS.map((c) => (
                  <th key={c.key} aria-sort={sortKey === c.key ? (desc ? "descending" : "ascending") : "none"}>
                    <button className="th-sort" onClick={() => sortBy(c.key)}>
                      {c.label}
                      {arrow(c.key)}
                    </button>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sorted.map((g) => (
                <tr key={g.id}>
                  <td>
                    <strong>{g.name}</strong>
                  </td>
                  {COLUMNS.map((c) => {
                    const st = c.targeted ? status(c.targeted, g[c.key] as number | null) : null;
                    return (
                      <td key={c.key} className="mono">
                        {st && (
                          <span
                            className={`dot-status status-${st}`}
                            role="img"
                            title={STATUS_TEXT[st]}
                            aria-label={STATUS_TEXT[st]}
                          />
                        )}
                        {c.format(g)}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}

function DailyTable({ days }: { days: DayMetrics[] }) {
  return (
    <div className="table-wrap">
      <table className="metrics">
        <thead>
          <tr>
            <th>Date</th>
            {COLUMNS.map((c) => (
              <th key={c.key}>{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {days.map((d) => (
            <tr key={d.date}>
              <td className="mono">{d.date}</td>
              {COLUMNS.map((c) => (
                <td key={c.key} className="mono">
                  {d.trips ? c.format(d) : "—"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
