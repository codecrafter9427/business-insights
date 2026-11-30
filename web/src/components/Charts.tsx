"use client";

type TrendPoint = { period: string; value: number };
type NamedValue = { label: string; value: number };

export function formatTick(value: number): string {
  if (Math.abs(value) >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (Math.abs(value) >= 1_000) return `${(value / 1_000).toFixed(1)}k`;
  if (Math.abs(value) < 1 && value !== 0) return value.toFixed(2);
  return String(Math.round(value));
}

export function trendDelta(series: TrendPoint[]): {
  pct: number | null;
  direction: "up" | "down" | "flat";
} | null {
  if (series.length < 2) return null;
  const first = series[0].value;
  const last = series[series.length - 1].value;
  if (first === 0) {
    if (last === 0) return { pct: 0, direction: "flat" };
    return { pct: null, direction: last > first ? "up" : "down" };
  }
  const pct = ((last - first) / Math.abs(first)) * 100;
  const direction = Math.abs(pct) < 0.05 ? "flat" : pct > 0 ? "up" : "down";
  return { pct, direction };
}

export function Sparkline({
  series,
  label,
}: {
  series: TrendPoint[];
  label?: string;
}) {
  if (series.length < 2) return null;
  const width = 88;
  const height = 28;
  const pad = 2;
  const values = series.map((s) => s.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const points = series.map((s, i) => {
    const x = pad + (i / (series.length - 1)) * (width - pad * 2);
    const y = pad + (height - pad * 2) - ((s.value - min) / span) * (height - pad * 2);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  });
  return (
    <svg
      className="sparkline"
      viewBox={`0 0 ${width} ${height}`}
      role="img"
      aria-label={label ?? "Trend sparkline"}
    >
      <polyline
        fill="none"
        stroke="var(--accent)"
        strokeWidth="1.75"
        strokeLinejoin="round"
        strokeLinecap="round"
        points={points.join(" ")}
      />
    </svg>
  );
}

export function TrendChart({
  series,
  title,
}: {
  series: TrendPoint[];
  title?: string;
}) {
  if (!series.length) {
    return <p className="muted small">No trend data for this range.</p>;
  }
  const width = 560;
  const height = 200;
  const pad = { top: 16, right: 12, bottom: 36, left: 44 };
  const innerW = width - pad.left - pad.right;
  const innerH = height - pad.top - pad.bottom;
  const values = series.map((s) => s.value);
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const points = series.map((s, i) => {
    const x =
      pad.left + (series.length === 1 ? innerW / 2 : (i / (series.length - 1)) * innerW);
    const y = pad.top + innerH - ((s.value - min) / span) * innerH;
    return { x, y, ...s };
  });
  const path = points
    .map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`)
    .join(" ");
  const area = `${path} L${points[points.length - 1].x},${pad.top + innerH} L${points[0].x},${pad.top + innerH} Z`;
  const gradId = `trendFill-${(title ?? "chart").replace(/\W+/g, "").slice(0, 24)}`;

  return (
    <figure className="chart-figure">
      {title ? <figcaption className="chart-caption">{title}</figcaption> : null}
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={title ?? "Trend chart"}
        className="chart-svg"
      >
        <defs>
          <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.22" />
            <stop offset="100%" stopColor="var(--accent)" stopOpacity="0.01" />
          </linearGradient>
        </defs>
        {[0, 0.5, 1].map((t) => {
          const y = pad.top + innerH * (1 - t);
          const v = min + span * t;
          return (
            <g key={t}>
              <line
                x1={pad.left}
                x2={width - pad.right}
                y1={y}
                y2={y}
                className="chart-grid"
              />
              <text x={pad.left - 8} y={y + 4} textAnchor="end" className="chart-axis">
                {formatTick(v)}
              </text>
            </g>
          );
        })}
        <path d={area} fill={`url(#${gradId})`} />
        <path d={path} className="chart-line" fill="none" />
        {points.map((p) => (
          <circle key={p.period} cx={p.x} cy={p.y} r={3} className="chart-dot">
            <title>
              {p.period}: {p.value}
            </title>
          </circle>
        ))}
        {points
          .filter((_, i) => i === 0 || i === points.length - 1 || i % 3 === 0)
          .map((p) => (
            <text
              key={`lbl-${p.period}`}
              x={p.x}
              y={height - 10}
              textAnchor="middle"
              className="chart-axis"
            >
              {p.period.slice(0, 7)}
            </text>
          ))}
      </svg>
    </figure>
  );
}

export function BreakdownChart({
  items,
  title,
}: {
  items: NamedValue[];
  title?: string;
}) {
  if (!items.length) {
    return <p className="muted small">No breakdown data for this range.</p>;
  }
  const max = Math.max(...items.map((i) => i.value), 1);
  return (
    <figure className="chart-figure">
      {title ? <figcaption className="chart-caption">{title}</figcaption> : null}
      <ul className="bar-list" aria-label={title ?? "Breakdown"}>
        {items.map((item) => (
          <li key={item.label}>
            <div className="bar-meta">
              <span>{item.label}</span>
              <span className="muted">{formatTick(item.value)}</span>
            </div>
            <div className="bar-track">
              <div
                className="bar-fill"
                style={{ width: `${Math.max(4, (item.value / max) * 100)}%` }}
              />
            </div>
          </li>
        ))}
      </ul>
    </figure>
  );
}

export function FunnelChart({
  items,
  title,
}: {
  items: NamedValue[];
  title?: string;
}) {
  if (!items.length) {
    return <p className="muted small">No funnel data for this range.</p>;
  }
  const max = Math.max(...items.map((i) => i.value), 1);
  return (
    <figure className="chart-figure">
      {title ? <figcaption className="chart-caption">{title}</figcaption> : null}
      <ul className="funnel-list" aria-label={title ?? "Funnel"}>
        {items.map((item, idx) => (
          <li key={item.label}>
            <div
              className="funnel-band"
              style={{
                width: `${Math.max(28, (item.value / max) * 100)}%`,
                opacity: 1 - idx * 0.12,
              }}
            >
              <span>{item.label}</span>
              <strong>{formatTick(item.value)}</strong>
            </div>
          </li>
        ))}
      </ul>
    </figure>
  );
}
