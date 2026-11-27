"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  api,
  type ConnectorConnection,
  type ConnectorCatalogItem,
  type ConnectorSyncRun,
} from "@/lib/api";
import { getDemoUser } from "@/lib/auth";

function statusClass(status: string): string {
  if (status === "connected") return "badge badge-ok";
  if (status === "degraded") return "badge badge-warn";
  if (status === "error") return "badge badge-danger";
  return "badge";
}

export default function ConnectorsPage() {
  const role = getDemoUser()?.role ?? "viewer";
  const isAdmin = role === "admin";
  const canMutate = role === "admin" || role === "analyst";

  const [enabled, setEnabled] = useState(false);
  const [items, setItems] = useState<ConnectorConnection[]>([]);
  const [catalog, setCatalog] = useState<ConnectorCatalogItem[]>([]);
  const [runs, setRuns] = useState<Record<string, ConnectorSyncRun[]>>({});
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [productKey, setProductKey] = useState("inventory_ai");
  const [baseUrl, setBaseUrl] = useState("http://localhost:8000");
  const [tokenById, setTokenById] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.listConnectors();
      setEnabled(res.enabled);
      setItems(res.items);
      setCatalog(res.catalog);
      if (res.catalog[0] && !res.items.length) {
        setProductKey(res.catalog[0].product_key);
        setBaseUrl(res.catalog[0].default_base_url);
      }
      const runMap: Record<string, ConnectorSyncRun[]> = {};
      if (res.enabled) {
        await Promise.all(
          res.items.map(async (c) => {
            try {
              const sr = await api.listConnectorSyncRuns(c.id);
              runMap[c.id] = sr.items.slice(0, 3);
            } catch {
              runMap[c.id] = [];
            }
          })
        );
      }
      setRuns(runMap);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load connectors");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    const meta = catalog.find((c) => c.product_key === productKey);
    if (meta) setBaseUrl(meta.default_base_url);
  }, [productKey, catalog]);

  async function onCreate(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    try {
      await api.createConnector({
        product_key: productKey,
        base_url: baseUrl,
      });
      setNotice(`Created ${productKey} connection.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Create failed");
    }
  }

  async function onConnect(id: string) {
    const token = tokenById[id]?.trim();
    if (!token) {
      setError("Enter the sibling connector API token before connecting.");
      return;
    }
    setBusyId(id);
    setError(null);
    setNotice(null);
    try {
      await api.connectConnector(id, { api_token: token });
      setTokenById((prev) => ({ ...prev, [id]: "" }));
      setNotice("Connected. Credentials stored server-side only.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Connect failed");
    } finally {
      setBusyId(null);
    }
  }

  async function onDisconnect(id: string) {
    setBusyId(id);
    setError(null);
    try {
      await api.disconnectConnector(id);
      setNotice("Disconnected — credential cleared.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Disconnect failed");
    } finally {
      setBusyId(null);
    }
  }

  async function onHealth(id: string) {
    setBusyId(id);
    setError(null);
    try {
      const res = await api.healthConnector(id);
      setNotice(
        res.ok
          ? `Health OK (${res.api_version ?? "v1"})`
          : `Health failed: ${res.error?.message ?? res.status}`
      );
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Health check failed");
    } finally {
      setBusyId(null);
    }
  }

  async function onSync(id: string) {
    setBusyId(id);
    setError(null);
    try {
      const run = await api.syncConnector(id);
      setNotice(
        `Sync ${run.status}: ${run.rows_written} row(s)` +
          (run.partial ? ` (partial; missing ${run.missing_codes.join(", ") || "—"})` : "")
      );
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sync failed");
    } finally {
      setBusyId(null);
    }
  }

  const unusedCatalog = catalog.filter(
    (c) => !items.some((i) => i.product_key === c.product_key)
  );

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Milestone 6</p>
          <h1>Connectors</h1>
          <p className="muted">
            Optional read-only links to Inventory AI, Sales CRM, Field Service,
            and Invoice AI. Data syncs into local datasets with provenance —
            KPI/AI never invent figures.
          </p>
        </div>
      </header>

      {!enabled ? (
        <div className="panel">
          <p>
            <span className="badge">Off</span>{" "}
            <strong>CONNECTORS_ENABLED</strong> is false (demo default). Seed
            and CSV paths are unchanged. Set{" "}
            <code>CONNECTORS_ENABLED=true</code> in the API{" "}
            <code>.env</code> and restart to manage connections.
          </p>
          {catalog.length > 0 ? (
            <div className="stack" style={{ marginTop: "1rem" }}>
              <p className="muted small">Planned products (catalog):</p>
              <ul className="plain-list">
                {catalog.map((c) => (
                  <li key={c.product_key}>
                    <strong>{c.display_name}</strong> ·{" "}
                    <code>{c.default_base_url}</code> · metrics{" "}
                    {c.metric_codes.join(", ")}
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      ) : null}

      {error ? <p className="error">{error}</p> : null}
      {notice ? <p className="notice">{notice}</p> : null}
      {loading ? <p className="muted">Loading…</p> : null}

      {enabled && isAdmin && unusedCatalog.length > 0 ? (
        <section className="panel">
          <h2>Add connection</h2>
          <form className="form-grid" onSubmit={onCreate}>
            <label>
              Product
              <select
                value={productKey}
                onChange={(e) => setProductKey(e.target.value)}
              >
                {unusedCatalog.map((c) => (
                  <option key={c.product_key} value={c.product_key}>
                    {c.display_name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Base URL (allowlisted)
              <input
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder="http://localhost:8000"
              />
            </label>
            <button type="submit" className="btn-primary">
              Create
            </button>
          </form>
        </section>
      ) : null}

      {enabled ? (
        <section className="stack" style={{ gap: "1rem" }}>
          {items.length === 0 && !loading ? (
            <p className="muted">No connections yet. Admin can create stubs above.</p>
          ) : null}
          {items.map((c) => (
            <article key={c.id} className="panel connector-card">
              <div className="row-between">
                <div>
                  <h2 style={{ margin: 0 }}>{c.display_name}</h2>
                  <p className="muted small">
                    <code>{c.product_key}</code> · {c.base_url}
                  </p>
                </div>
                <span className={statusClass(c.status)}>{c.status}</span>
              </div>
              <p className="small">
                Metrics: {c.metric_codes.join(", ") || "—"}
                {c.last_sync_at
                  ? ` · Last sync ${new Date(c.last_sync_at).toLocaleString()}`
                  : " · Never synced"}
                {c.has_credential
                  ? ` · Token ${c.token_hint ?? "••••"}`
                  : " · No credential"}
              </p>
              {c.last_error ? (
                <p className="error small">{c.last_error}</p>
              ) : null}

              {isAdmin ? (
                <div className="form-grid" style={{ marginTop: "0.75rem" }}>
                  <label>
                    Sibling API token
                    <input
                      type="password"
                      autoComplete="off"
                      value={tokenById[c.id] ?? ""}
                      onChange={(e) =>
                        setTokenById((prev) => ({
                          ...prev,
                          [c.id]: e.target.value,
                        }))
                      }
                      placeholder="INSIGHTS_CONNECTOR_TOKEN from sibling"
                    />
                  </label>
                  <div className="btn-row">
                    <button
                      type="button"
                      className="btn-primary"
                      disabled={busyId === c.id}
                      onClick={() => void onConnect(c.id)}
                    >
                      Connect
                    </button>
                    <button
                      type="button"
                      className="btn-ghost"
                      disabled={busyId === c.id}
                      onClick={() => void onDisconnect(c.id)}
                    >
                      Disconnect
                    </button>
                  </div>
                </div>
              ) : null}

              {canMutate ? (
                <div className="btn-row" style={{ marginTop: "0.75rem" }}>
                  <button
                    type="button"
                    className="btn-ghost"
                    disabled={busyId === c.id}
                    onClick={() => void onHealth(c.id)}
                  >
                    Health
                  </button>
                  <button
                    type="button"
                    className="btn-primary"
                    disabled={busyId === c.id || !c.has_credential}
                    onClick={() => void onSync(c.id)}
                  >
                    Sync now
                  </button>
                </div>
              ) : (
                <p className="muted small">Viewer: status only.</p>
              )}

              {(runs[c.id] ?? []).length > 0 ? (
                <div style={{ marginTop: "0.75rem" }}>
                  <p className="muted small">Recent sync runs</p>
                  <ul className="plain-list small">
                    {(runs[c.id] ?? []).map((r) => (
                      <li key={r.id}>
                        <span className={statusClass(r.status)}>{r.status}</span>{" "}
                        {r.rows_written} rows
                        {r.partial ? " · partial" : ""}
                        {r.finished_at
                          ? ` · ${new Date(r.finished_at).toLocaleString()}`
                          : ""}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}
            </article>
          ))}
        </section>
      ) : null}
    </div>
  );
}
