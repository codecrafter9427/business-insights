"use client";

import { useCallback, useEffect, useState } from "react";
import {
  api,
  downloadWithAuth,
  type Dashboard,
  type DatasetRow,
} from "@/lib/api";

const DEFAULT_START = "2025-11-01";
const DEFAULT_END = "2026-10-31";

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

export default function DashboardPage() {
  const [start, setStart] = useState(DEFAULT_START);
  const [end, setEnd] = useState(DEFAULT_END);
  const [dash, setDash] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [drillCode, setDrillCode] = useState<string | null>(null);
  const [drillRows, setDrillRows] = useState<DatasetRow[]>([]);
  const [drillMeta, setDrillMeta] = useState<string>("");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getDefaultDashboard(start, end);
      setDash(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  }, [start, end]);

  useEffect(() => {
    void load();
  }, [load]);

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
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed");
    }
  }

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Executive</p>
          <h1>{dash?.name ?? "Dashboard"}</h1>
          <p className="muted">
            Deterministic KPIs from seeded / imported datasets. Formula, sources,
            and date range shown on each card.
          </p>
        </div>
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
          <button type="button" className="btn-primary" onClick={() => void exportCsv()}>
            Export CSV
          </button>
        </div>
      </header>

      {error ? <p className="error">{error}</p> : null}
      {loading ? <p className="muted">Loading KPIs…</p> : null}

      {dash ? (
        <section className="kpi-grid" aria-label="KPI cards">
          {dash.widgets.map((w) => (
            <article key={w.id} className="kpi-card">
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
              <p className="kpi-value">{formatValue(w.value, w.unit)}</p>
              <p className="muted small">
                {dash.period_start} → {dash.period_end}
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
          ))}
        </section>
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
