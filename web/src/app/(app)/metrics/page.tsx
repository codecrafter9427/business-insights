"use client";

import { useEffect, useState } from "react";
import { api, type MetricDefinition } from "@/lib/api";

export default function MetricsPage() {
  const [items, setItems] = useState<MetricDefinition[]>([]);
  const [selected, setSelected] = useState<MetricDefinition | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const data = await api.listMetricDefinitions();
        setItems(data.items);
        setSelected(data.items[0] ?? null);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load metrics");
      }
    })();
  }, []);

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Definitions</p>
          <h1>Metric definitions</h1>
          <p className="muted">
            Formula, source fields, refresh cadence, and caveats for each KPI.
          </p>
        </div>
      </header>

      {error ? <p className="error">{error}</p> : null}

      <div className="split">
        <ul className="metric-list">
          {items.map((m) => (
            <li key={m.id}>
              <button
                type="button"
                className={
                  selected?.id === m.id ? "metric-item active" : "metric-item"
                }
                onClick={() => setSelected(m)}
              >
                <strong>{m.name}</strong>
                <span className="muted small">{m.code}</span>
              </button>
            </li>
          ))}
        </ul>

        {selected ? (
          <article className="panel metric-detail">
            <h2>{selected.name}</h2>
            <p className="muted">{selected.description}</p>
            <dl className="meta-list">
              <div>
                <dt>Code</dt>
                <dd>
                  <code>{selected.code}</code>
                </dd>
              </div>
              <div>
                <dt>Formula</dt>
                <dd>
                  <code>{selected.formula}</code>
                </dd>
              </div>
              <div>
                <dt>Source fields</dt>
                <dd>{selected.source_fields.join(", ")}</dd>
              </div>
              <div>
                <dt>Unit</dt>
                <dd>{selected.unit}</dd>
              </div>
              <div>
                <dt>Refresh</dt>
                <dd>{selected.refresh_cadence}</dd>
              </div>
              <div>
                <dt>Caveats / date notes</dt>
                <dd>{selected.caveats ?? "None"}</dd>
              </div>
            </dl>
          </article>
        ) : null}
      </div>
    </div>
  );
}
