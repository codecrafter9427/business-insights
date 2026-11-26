"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  api,
  type AlertFiring,
  type AlertRule,
  type MetricDefinition,
} from "@/lib/api";
import { getDemoUser } from "@/lib/auth";

const DEFAULT_START = "2025-11-01";
const DEFAULT_END = "2026-10-31";

function formatValue(value: number, unit: string): string {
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

export default function AlertsPage() {
  const [rules, setRules] = useState<AlertRule[]>([]);
  const [firings, setFirings] = useState<AlertFiring[]>([]);
  const [metrics, setMetrics] = useState<MetricDefinition[]>([]);
  const [triggeredCount, setTriggeredCount] = useState(0);
  const [start, setStart] = useState(DEFAULT_START);
  const [end, setEnd] = useState(DEFAULT_END);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [name, setName] = useState("");
  const [metricCode, setMetricCode] = useState("expenses");
  const [condition, setCondition] = useState<"above" | "below">("above");
  const [threshold, setThreshold] = useState("45000");
  const role = getDemoUser()?.role ?? "viewer";
  const canMutate = role === "admin" || role === "analyst";

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ruleRes, evalRes, metricRes] = await Promise.all([
        api.listAlertRules(),
        api.evaluateAlerts(start, end),
        api.listMetricDefinitions(),
      ]);
      setRules(ruleRes.items);
      setFirings(evalRes.firings);
      setTriggeredCount(evalRes.triggered_count);
      setMetrics(metricRes.items);
      if (metricRes.items[0]) {
        setMetricCode((prev) => prev || metricRes.items[0].code);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load alerts");
    } finally {
      setLoading(false);
    }
  }, [start, end]);

  useEffect(() => {
    void load();
  }, [load]);

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api.createAlertRule({
        name,
        metric_code: metricCode,
        condition,
        threshold: Number(threshold),
        is_active: true,
      });
      setName("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Create failed");
    }
  }

  async function toggleActive(rule: AlertRule) {
    try {
      await api.patchAlertRule(rule.id, { is_active: !rule.is_active });
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed");
    }
  }

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Monitoring</p>
          <h1>Alerts</h1>
          <p className="muted">
            In-app threshold alerts only — no paid push or SMS. Evaluate against
            the selected date range.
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
          <button type="button" className="btn-primary" onClick={() => void load()}>
            Evaluate
          </button>
        </div>
      </header>

      {error ? <p className="error">{error}</p> : null}
      {loading ? <p className="muted">Loading alerts…</p> : null}

      <section className="panel" aria-label="Triggered alerts">
        <div className="panel-head">
          <h2>Current firings</h2>
          <span className={triggeredCount > 0 ? "badge-alert" : "badge"}>
            {triggeredCount} triggered
          </span>
        </div>
        {firings.length === 0 ? (
          <p className="muted">No active rules to evaluate.</p>
        ) : (
          <ul className="alert-list">
            {firings.map((f) => (
              <li
                key={f.rule_id}
                className={f.triggered ? "alert-item triggered" : "alert-item"}
              >
                <div>
                  <strong>{f.rule_name}</strong>
                  <p className="muted small">{f.message}</p>
                </div>
                <div className="alert-meta">
                  <span>
                    {formatValue(f.current_value, f.unit)} vs{" "}
                    {formatValue(f.threshold, f.unit)}
                  </span>
                  <span className="muted small">
                    {f.condition} · {f.metric_code}
                  </span>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="panel" aria-label="Alert rules">
        <h2>Rules</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Metric</th>
                <th>Condition</th>
                <th>Threshold</th>
                <th>Active</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {rules.map((r) => (
                <tr key={r.id}>
                  <td>{r.name}</td>
                  <td>{r.metric_name ?? r.metric_code}</td>
                  <td>{r.condition}</td>
                  <td>{r.threshold}</td>
                  <td>{r.is_active ? "Yes" : "No"}</td>
                  <td>
                    {canMutate ? (
                      <button
                        type="button"
                        className="btn-ghost small-btn"
                        onClick={() => void toggleActive(r)}
                      >
                        {r.is_active ? "Disable" : "Enable"}
                      </button>
                    ) : (
                      "—"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {canMutate ? (
        <section className="panel" aria-label="Create alert">
          <h2>New threshold rule</h2>
          <form className="form-grid" onSubmit={(e) => void onCreate(e)}>
            <label>
              Name
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
                placeholder="e.g. High opex watch"
              />
            </label>
            <label>
              Metric
              <select
                value={metricCode}
                onChange={(e) => setMetricCode(e.target.value)}
              >
                {metrics.map((m) => (
                  <option key={m.code} value={m.code}>
                    {m.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Condition
              <select
                value={condition}
                onChange={(e) =>
                  setCondition(e.target.value as "above" | "below")
                }
              >
                <option value="above">Above</option>
                <option value="below">Below</option>
              </select>
            </label>
            <label>
              Threshold
              <input
                type="number"
                step="any"
                value={threshold}
                onChange={(e) => setThreshold(e.target.value)}
                required
              />
            </label>
            <button type="submit" className="btn-primary">
              Create rule
            </button>
          </form>
        </section>
      ) : (
        <p className="muted">Viewer role is read-only for alert rules.</p>
      )}
    </div>
  );
}
