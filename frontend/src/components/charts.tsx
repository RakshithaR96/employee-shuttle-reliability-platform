import { useEffect, useRef, useState } from "react";

/**
 * Small single-series SVG charts (no chart library). Each has a hover
 * tooltip, a recessive grid and labels in text colours; the data is also
 * available as a table elsewhere on the page.
 */

export interface Point {
  label: string; // x label (a date)
  value: number | null; // null = no data that day (gap)
  detail?: string; // extra tooltip line
}

const H = 220;
const PAD = { top: 14, right: 14, bottom: 26, left: 40 };

function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(600);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(280, entry.contentRect.width)));
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

function shortDate(iso: string) {
  const d = new Date(`${iso}T00:00:00`);
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

/** Evenly spaced x labels, as many as fit (about 64px each). */
function xTicks(n: number, innerWidth: number): number[] {
  if (n <= 1) return [0];
  const fit = Math.max(2, Math.floor(innerWidth / 64));
  const step = Math.max(1, Math.ceil(n / fit));
  const ticks: number[] = [];
  for (let i = 0; i < n; i += step) ticks.push(i);
  if (ticks[ticks.length - 1] !== n - 1 && n - 1 - ticks[ticks.length - 1] >= step / 2) ticks.push(n - 1);
  return ticks;
}

interface ChartProps {
  points: Point[];
  format: (v: number) => string;
  max?: number;
  /** Dashed reference line; name it in the chart's caption. */
  target?: number;
  label: string; // accessible name
}

function Frame({
  points,
  format,
  yMax,
  target,
  label,
  children,
}: Omit<ChartProps, "max"> & {
  yMax: number;
  children: (geo: { x: (i: number) => number; y: (v: number) => number; band: number; width: number }) => React.ReactNode;
}) {
  const [ref, width] = useWidth<HTMLDivElement>();
  const [hover, setHover] = useState<number | null>(null);
  const n = points.length;
  const innerW = width - PAD.left - PAD.right;
  const innerH = H - PAD.top - PAD.bottom;
  const band = innerW / Math.max(1, n);
  const x = (i: number) => PAD.left + band * (i + 0.5);
  const y = (v: number) => PAD.top + innerH - (v / yMax) * innerH;
  const grid = [0, 0.25, 0.5, 0.75, 1].map((f) => f * yMax);

  function onMove(e: React.MouseEvent<SVGRectElement>) {
    const box = e.currentTarget.getBoundingClientRect();
    const i = Math.floor((e.clientX - box.left) / (box.width / n));
    setHover(Math.min(n - 1, Math.max(0, i)));
  }

  const hovered = hover === null ? null : points[hover];
  const tipLeft = hover === null ? 0 : Math.min(Math.max(x(hover), 70), width - 70);

  return (
    <div className="chart" ref={ref}>
      <svg width={width} height={H} role="img" aria-label={label}>
        {grid.map((g) => (
          <g key={g}>
            <line className="grid" x1={PAD.left} x2={width - PAD.right} y1={y(g)} y2={y(g)} />
            <text className="axis" x={PAD.left - 8} y={y(g)} dy="0.32em" textAnchor="end">
              {format(g)}
            </text>
          </g>
        ))}
        {xTicks(n, innerW).map((i) => (
          <text key={i} className="axis" x={x(i)} y={H - 6} textAnchor="middle">
            {shortDate(points[i].label)}
          </text>
        ))}
        {target !== undefined && (
          <line className="target" x1={PAD.left} x2={width - PAD.right} y1={y(target)} y2={y(target)} />
        )}
        {hover !== null && <line className="crosshair" x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + innerH} />}
        {children({ x, y, band, width })}
        {hover !== null && hovered?.value !== null && hovered && (
          <circle className="hover-dot" cx={x(hover)} cy={y(hovered.value as number)} r={5} />
        )}
        <rect
          x={PAD.left}
          y={PAD.top}
          width={innerW}
          height={innerH}
          fill="transparent"
          onMouseMove={onMove}
          onMouseLeave={() => setHover(null)}
        />
      </svg>
      {hovered && (
        <div className="tooltip" style={{ left: tipLeft }} role="status">
          <strong>{shortDate(hovered.label)}</strong>
          <span>{hovered.value === null ? "No trips" : format(hovered.value)}</span>
          {hovered.detail && <span className="muted">{hovered.detail}</span>}
        </div>
      )}
    </div>
  );
}

/** Line with gaps where a day has no data. */
export function LineChart({ points, format, max = 100, target, label }: ChartProps) {
  return (
    <Frame points={points} format={format} yMax={max} target={target} label={label}>
      {({ x, y }) => {
        const segments: string[] = [];
        let current = "";
        points.forEach((p, i) => {
          if (p.value === null) {
            if (current) segments.push(current);
            current = "";
          } else {
            current += `${current ? "L" : "M"}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`;
          }
        });
        if (current) segments.push(current);
        return (
          <g className="series">
            {segments.map((d) => (
              <path key={d} d={d} className="line" />
            ))}
            {points.map((p, i) =>
              p.value === null ? null : <circle key={i} cx={x(i)} cy={y(p.value)} r={4} className="marker" />,
            )}
          </g>
        );
      }}
    </Frame>
  );
}

/** Bars anchored at zero with rounded data ends and a 2px gap. */
export function BarChart({ points, format, max, label }: ChartProps) {
  const top = Math.max(1, max ?? 0, ...points.map((p) => p.value ?? 0));
  const yMax = Math.ceil(top / 4) * 4;
  return (
    <Frame points={points} format={format} yMax={yMax} label={label}>
      {({ x, y, band }) => {
        const w = Math.max(2, Math.min(18, band - 2));
        const base = y(0);
        return (
          <g className="series">
            {points.map((p, i) => {
              if (!p.value) return null;
              const left = x(i) - w / 2;
              const topY = y(p.value);
              const r = Math.min(4, w / 2, base - topY);
              const d = `M${left},${base}V${topY + r}Q${left},${topY} ${left + r},${topY}H${left + w - r}Q${left + w},${topY} ${left + w},${topY + r}V${base}Z`;
              return <path key={i} d={d} className="bar" />;
            })}
          </g>
        );
      }}
    </Frame>
  );
}
