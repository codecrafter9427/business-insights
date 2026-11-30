"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  BreakdownChart,
  FunnelChart,
  Sparkline,
  TrendChart,
  trendDelta,
} from "@/components/Charts";
import {
  api,
  downloadWithAuth,
  type Dashboard,
  type DashboardWidget,
  type DatasetRow,
} from "@/lib/api";
import { getDemoUser } from "@/lib/auth";

const DEFAULT_START = "2025-11-01";
const DEFAULT_END = "2026-10-31";

const PRESETS: Array<{ label: string; start: string; end: string }> = [
  { label: "Full seed", start: "2025-11-01", end: "2026-10-31" },
  { label: "Last 3 mo", start: "2026-08-01", end: "2026-10-31" },
  { label: "Last 6 mo", start: "2026-05-01", end: "2026-10-31" },
  { label: "Oct 2026", start: "2026-10-01", end: "2026-10-31" },
];

function formatValue(value: number | null, unit: string | null): string {
  if (value == null) return "—";
  if (unit === "ratio") return `${(value * 100).toFixed(1)}%`;
  if (unit === "currency") {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      maximumFractionDigits: 0,
    }).format(value);
  }
  return value.toLocaleString();
}

function ChartWidget({ widget }: { widget: DashboardWidget }) {
  const chart = widget.chart;
  if (!chart) return <p className="muted small">No chart payload.</p>;
  if (chart.kind === "trend") {
    return (
      <TrendChart
        title={widget.title}
        series={(chart.series ?? []).map((s) => ({
          period: s.period,
          value: s.value,
        }))}
      />
    );
  }
  if (chart.kind === "breakdown") {
    return (
      <BreakdownChart
        title={widget.title}
        items={(chart.items ?? []).map((i) => ({
          label: i.dimension ?? "—",
          value: i.value,
        }))}
      />
    );
  }
  return (
    <FunnelChart
      title={widget.title}
      items={(chart.items ?? []).map((i) => ({
        label: i.stage ?? "—",
        value: i.value,
      }))}
    />
  );
}

function KpiProvenance({ caveats }: { caveats: string | null | undefined }) {
  if (caveats?.includes("Source:")) {
    return (
      <p className="small">
        <span className="badge badge-ok">Synced</span>{" "}
        <span className="muted">
          {caveats.split("Source:")[1]?.trim() ?? "connector"}
        </span>
      </p>
    );
  }
  return (
    <p className="small">
      <span className="badge">Seed/CSV</span>
    </p>
  );
}

function KpiTrendCue({
  series,
}: {
  series: Array<{ period: string; value: number }> | null;
}) {
  if (!series || series.length < 2) return null;
  const delta = trendDelta(series);
  if (!delta) return null;
  const label =
    delta.pct == null
      ? delta.direction === "flat"
        ? "Flat vs series start"
        : delta.direction === "up"
          ? "Up vs series start"
          : "Down vs series start"
      : `${delta.pct > 0 ? "+" : ""}${delta.pct.toFixed(1)}% vs series start`;
  return (
    <div className="kpi-trend">
      <Sparkline series={series} label="Period sparkline" />
      <span className={`trend-delta ${delta.direction}`}>{label}</span>
    </div>
  );
}

export default function DashboardPage() {
  const [start, setStart] = useState(DEFAULT_START);
  const [end, setEnd] = useState(DEFAULT_END);
  const [dash, setDash] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [drillCode, setDrillCode] = useState<string | null>(null);
  const [drillRows, setDrillRows] = useState<DatasetRow[]>([]);
  const [drillMeta, setDrillMeta] = useState<string>("");
  const [customize, setCustomize] = useState(false);
  const [draft, setDraft] = useState<DashboardWidget[]>([]);
  const [saving, setSaving] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [connectorSummary, setConnectorSummary] = useState<string | null>(null);
  const role = getDemoUser()?.role ?? "viewer";
  const canMutate = role === "admin" || role === "analyst";

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getDefaultDashboard(start, end, customize);
      setDash(data);
      if (customize) setDraft([...data.widgets].sort((a, b) => a.position - b.position));
      try {
        const connectors = await api.listConnectors();
        if (!connectors.enabled) {
          setConnectorSummary(null);
        } else if (connectors.items.length === 0) {
          setConnectorSummary("Connectors enabled — none configured (seed/CSV).");
        } else {
          const bits = connectors.items.map((c) => {
            const sync = c.last_sync_at
              ? `synced ${new Date(c.last_sync_at).toLocaleDateString()}`
              : "never synced";
            return `${c.display_name}: ${c.status} (${sync})`;
          });
          setConnectorSummary(bits.join(" · "));
        }
      } catch {
        setConnectorSummary(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  }, [start, end, customize]);

  useEffect(() => {
    void load();
  }, [load]);

  const visibleWidgets = useMemo(() => {
    const source = customize ? draft : dash?.widgets ?? [];
    return source
      .filter((w) => (customize ? true : w.is_visible))
      .sort((a, b) => a.position - b.position);
  }, [customize, draft, dash]);

  const kpiWidgets = visibleWidgets.filter((w) => w.widget_type === "kpi");
  const chartWidgets = visibleWidgets.filter((w) => w.widget_type !== "kpi");

  const trendByMetric = useMemo(() => {
    const map = new Map<string, Array<{ period: string; value: number }>>();
    for (const w of chartWidgets) {
      if (w.chart?.kind === "trend" && w.metric_code && w.chart.series?.length) {
        map.set(
          w.metric_code,
          w.chart.series.map((s) => ({ period: s.period, value: s.value }))
        );
      }
    }
    return map;
  }, [chartWidgets]);

  const featured = kpiWidgets[0] ?? null;
  const secondaryKpis = kpiWidgets.slice(1);

  async function openDrill(code: string) {
    setDrillCode(code);
    setDrillRows([]);
    try {
      const data = await api.drillMetric(code, start, end);
      setDrillRows(data.items);
      setDrillMeta(
        `${data.dataset_name ?? "Dataset"} · ${data.total} row(s)`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Drill failed");
    }
  }

  async function exportCsv() {
    try {
      await downloadWithAuth(
        api.exportMetricsCsvUrl(start, end),
        "metrics.csv"
      );
      setNotice("Exported metrics.csv");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed");
    }
  }

  function moveWidget(id: string, dir: -1 | 1) {
    setDraft((prev) => {
      const ordered = [...prev].sort((a, b) => a.position - b.position);
      const idx = ordered.findIndex((w) => w.id === id);
      const swap = idx + dir;
      if (idx < 0 || swap < 0 || swap >= ordered.length) return prev;
      const next = [...ordered];
      [next[idx], next[swap]] = [next[swap], next[idx]];
      return next.map((w, position) => ({ ...w, position }));
    });
  }

  function toggleVisible(id: string) {
    setDraft((prev) =>
      prev.map((w) => (w.id === id ? { ...w, is_visible: !w.is_visible } : w))
    );
  }

  async function saveLayout() {
    if (!dash) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await api.updateDashboardLayout(dash.id, {
        layout: { ...(dash.layout ?? {}), customized: true },
        widgets: draft.map((w, position) => ({
          id: w.id,
          position,
          is_visible: w.is_visible,
        })),
      });
      setDash(updated);
      setDraft(updated.widgets);
      setNotice("Layout saved");
      setCustomize(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save layout failed");
    } finally {
      setSaving(false);
    }
  }

  async function resetDemo() {
    if (
      !window.confirm(
        "Reset all demo data to the seeded baseline? This cannot be undone."
      )
    ) {
      return;
    }
    setResetting(true);
    setError(null);
    try {
      const res = await api.resetDemo();
      setNotice(res.message);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo reset failed");
    } finally {
      setResetting(false);
    }
  }

  function renderKpiCard(w: DashboardWidget, featuredCard: boolean) {
    const series = w.metric_code ? trendByMetric.get(w.metric_code) ?? null : null;
    return (
      <article
        key={w.id}
        className={`kpi-card${featuredCard ? " featured" : ""}${customize && !w.is_visible ? " dimmed" : ""}`}
      >
        <div className="kpi-card-top">
          <h2>{w.title}</h2>
          <button
            type="button"
            className="btn-ghost small-btn"
            onClick={() => w.metric_code && void openDrill(w.metric_code)}
            disabled={!w.metric_code}
          >
            Drill
          </button>
        </div>
        <KpiProvenance caveats={w.caveats} />
        <p className="kpi-value">{formatValue(w.value, w.unit)}</p>
        <KpiTrendCue series={series} />
        <p className="muted small">
          {dash?.period_start} → {dash?.period_end}
          {w.row_count != null ? ` · ${w.row_count} source rows` : ""}
        </p>
        <dl className="meta-list">
          <div>
            <dt>Formula</dt>
            <dd>
              <code>{w.formula ?? "—"}</code>
            </dd>
          </div>
          <div>
            <dt>Sources</dt>
            <dd>{(w.source_fields ?? []).join(", ") || "—"}</dd>
          </div>
          {w.caveats ? (
            <div>
              <dt>Caveats</dt>
              <dd>{w.caveats}</dd>
            </div>
          ) : null}
        </dl>
      </article>
    );
  }

  return (
    <div className="page page-wide">
      <header className="page-header">
        <div>
          <p className="eyebrow">Executive</p>
          <h1>{dash?.name ?? "Dashboard"}</h1>
          <p className="muted">
            Deterministic KPIs with formula, sources, and caveats. Sparklines
            use the same retrieved trend series — no invented figures.
          </p>
        </div>
      </header>

      <div className="command-bar">
        <div className="toolbar">
          <label className="field-inline">
            From
            <input
              type="date"
              value={start}
              onChange={(e) => setStart(e.target.value)}
            />
          </label>
          <label className="field-inline">
            To
            <input
              type="date"
              value={end}
              onChange={(e) => setEnd(e.target.value)}
            />
          </label>
          <button type="button" className="btn-ghost" onClick={() => void load()}>
            Apply
          </button>
        </div>
        <div className="toolbar">
          <button type="button" className="btn-primary" onClick={() => void exportCsv()}>
            Export CSV
          </button>
          {canMutate ? (
            <button
              type="button"
              className="btn-ghost"
              onClick={() => {
                setCustomize((c) => !c);
                setNotice(null);
              }}
            >
              {customize ? "Cancel layout" : "Customize layout"}
            </button>
          ) : null}
          {role === "admin" ? (
            <button
              type="button"
              className="btn-ghost"
              disabled={resetting}
              onClick={() => void resetDemo()}
            >
              {resetting ? "Resetting…" : "Demo reset"}
            </button>
          ) : null}
        </div>
      </div>

      <div className="preset-row" role="group" aria-label="Date presets">
        {PRESETS.map((p) => (
          <button
            key={p.label}
            type="button"
            className={
              start === p.start && end === p.end ? "chip active" : "chip"
            }
            onClick={() => {
              setStart(p.start);
              setEnd(p.end);
            }}
          >
            {p.label}
          </button>
        ))}
      </div>

      {error ? <p className="error">{error}</p> : null}
      {notice ? <p className="notice">{notice}</p> : null}
      {connectorSummary ? (
        <div className="status-banner" role="status">
          <span className="badge badge-ok">Connectors</span>
          <span className="muted">{connectorSummary}</span>
        </div>
      ) : null}
      {loading ? <p className="muted">Loading KPIs…</p> : null}

      {customize && canMutate ? (
        <section className="panel" aria-label="Layout customization">
          <div className="panel-head">
            <h2>Reorder / hide widgets</h2>
            <button
              type="button"
              className="btn-primary"
              disabled={saving}
              onClick={() => void saveLayout()}
            >
              {saving ? "Saving…" : "Save layout"}
            </button>
          </div>
          <ul className="layout-list">
            {draft
              .slice()
              .sort((a, b) => a.position - b.position)
              .map((w) => (
                <li key={w.id} className={!w.is_visible ? "dimmed" : undefined}>
                  <span>
                    {w.title}{" "}
                    <span className="muted small">({w.widget_type})</span>
                  </span>
                  <span className="layout-actions">
                    <button
                      type="button"
                      className="btn-ghost small-btn"
                      onClick={() => moveWidget(w.id, -1)}
                    >
                      Up
                    </button>
                    <button
                      type="button"
                      className="btn-ghost small-btn"
                      onClick={() => moveWidget(w.id, 1)}
                    >
                      Down
                    </button>
                    <button
                      type="button"
                      className="btn-ghost small-btn"
                      onClick={() => toggleVisible(w.id)}
                    >
                      {w.is_visible ? "Hide" : "Show"}
                    </button>
                  </span>
                </li>
              ))}
          </ul>
        </section>
      ) : null}

      {dash ? (
        <>
          <p className="section-label">Key performance</p>
          <section className="kpi-grid" aria-label="KPI cards">
            {featured ? (
              <div className="kpi-primary">
                {renderKpiCard(featured, true)}
                {secondaryKpis[0]
                  ? renderKpiCard(secondaryKpis[0], false)
                  : null}
              </div>
            ) : null}
            {secondaryKpis.slice(1).map((w) => renderKpiCard(w, false))}
          </section>

          <p className="section-label">Trends &amp; breakdowns</p>
          <section className="chart-grid" aria-label="Charts">
            {chartWidgets.map((w) => (
              <article
                key={w.id}
                className={`panel chart-panel${customize && !w.is_visible ? " dimmed" : ""}`}
              >
                <div className="panel-head">
                  <h2>{w.title}</h2>
                  {w.metric_code ? (
                    <button
                      type="button"
                      className="btn-ghost small-btn"
                      onClick={() => void openDrill(w.metric_code!)}
                    >
                      Drill
                    </button>
                  ) : null}
                </div>
                <ChartWidget widget={w} />
              </article>
            ))}
          </section>
        </>
      ) : null}

      {drillCode ? (
        <section className="panel" aria-label="KPI drill">
          <div className="panel-head">
            <h2>Drill: {drillCode}</h2>
            <button
              type="button"
              className="btn-ghost"
              onClick={() => setDrillCode(null)}
            >
              Close
            </button>
          </div>
          <p className="muted small">{drillMeta}</p>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Period</th>
                  <th>Dimension</th>
                  <th>Measures</th>
                </tr>
              </thead>
              <tbody>
                {drillRows.map((r) => (
                  <tr key={r.id}>
                    <td>{r.period_date}</td>
                    <td>{r.dimension_key}</td>
                    <td>
                      <code>{JSON.stringify(r.measures)}</code>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}
    </div>
  );
}
