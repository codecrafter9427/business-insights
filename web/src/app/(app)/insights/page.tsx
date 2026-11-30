"use client";

import { useState } from "react";
import { api, type AIResponse } from "@/lib/api";

type Tab = "ask" | "weekly" | "story";

const METRICS = [
  { code: "revenue", label: "Revenue" },
  { code: "expenses", label: "Expenses" },
  { code: "gross_margin", label: "Gross Margin" },
  { code: "receivables", label: "Receivables" },
  { code: "inventory_value", label: "Inventory Value" },
  { code: "service_completion_rate", label: "Service Completion" },
];

export default function InsightsPage() {
  const [tab, setTab] = useState<Tab>("ask");
  const [question, setQuestion] = useState("What was our revenue last month?");
  const [metricCode, setMetricCode] = useState("revenue");
  const [askMetric, setAskMetric] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [response, setResponse] = useState<AIResponse | null>(null);

  function options(): Record<string, string> {
    const opts: Record<string, string> = {};
    if (start) opts.start_date = start;
    if (end) opts.end_date = end;
    if (tab === "story" && metricCode) opts.metric_code = metricCode;
    if (tab === "ask" && askMetric) opts.metric_code = askMetric;
    return opts;
  }

  async function run() {
    setLoading(true);
    setError(null);
    setResponse(null);
    try {
      const opts = options();
      let data: AIResponse;
      if (tab === "ask") {
        data = await api.askMetrics(question, opts);
      } else if (tab === "weekly") {
        data = await api.weeklySummary("Weekly summary", opts);
      } else {
        data = await api.metricStory(
          question || `Explain ${metricCode} changes`,
          opts
        );
      }
      setResponse(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "AI request failed");
    } finally {
      setLoading(false);
    }
  }

  const result = response?.result ?? null;

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Explainable AI</p>
          <h1>Insights</h1>
          <p className="muted">
            Ask metrics, period summary, and Metric Story. Answers use
            allowlisted retrieved KPIs only — no fabricated figures.
          </p>
        </div>
      </header>

      <div className="tab-row" role="tablist" aria-label="AI tools">
        {(
          [
            ["ask", "Ask metrics"],
            ["weekly", "Weekly summary"],
            ["story", "Metric Story"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            className={tab === id ? "tab active" : "tab"}
            onClick={() => {
              setTab(id);
              setResponse(null);
              setError(null);
            }}
          >
            {label}
          </button>
        ))}
      </div>

      <section className="panel">
        <div className="form-grid">
          {tab !== "weekly" ? (
            <label>
              {tab === "ask" ? "Question" : "Focus prompt"}
              <textarea
                rows={3}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder={
                  tab === "ask"
                    ? "What was revenue last month?"
                    : "Explain what changed in revenue"
                }
              />
            </label>
          ) : (
            <p className="muted small">
              Compares the latest seeded month to the prior equal-length period
              (monthly cadence). Optional date range overrides the current
              period.
            </p>
          )}

          <div className="toolbar">
            {tab === "ask" && (
              <label className="field-inline">
                Metric override
                <select
                  value={askMetric}
                  onChange={(e) => setAskMetric(e.target.value)}
                >
                  <option value="">Auto from question</option>
                  {METRICS.map((m) => (
                    <option key={m.code} value={m.code}>
                      {m.label}
                    </option>
                  ))}
                </select>
              </label>
            )}
            {tab === "story" && (
              <label className="field-inline">
                Metric
                <select
                  value={metricCode}
                  onChange={(e) => setMetricCode(e.target.value)}
                >
                  {METRICS.map((m) => (
                    <option key={m.code} value={m.code}>
                      {m.label}
                    </option>
                  ))}
                </select>
              </label>
            )}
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
            <button
              type="button"
              className="btn-primary"
              onClick={() => void run()}
              disabled={loading}
            >
              {loading ? "Running…" : tab === "story" ? "Build story" : "Run"}
            </button>
          </div>
        </div>
      </section>

      {error ? <p className="error">{error}</p> : null}

      {result ? (
        <section className="panel ai-result" aria-live="polite">
          <div className="panel-head">
            <h2>
              {tab === "story"
                ? String(result.title ?? "Metric Story")
                : tab === "weekly"
                  ? "Weekly summary"
                  : "Verified answer"}
            </h2>
            <span className="badge">
              {String(result.provider ?? "demo")} · AI labeled
            </span>
          </div>

          {result.insufficient_data ? (
            <p className="error">
              {String(result.answer ?? result.summary ?? result.what_changed)}
            </p>
          ) : tab === "story" ? (
            <div className="story-layout">
              <div className="story-hero">
                <p className="eyebrow" style={{ marginBottom: "0.5rem" }}>
                  What changed
                </p>
                <p>{String(result.what_changed)}</p>
              </div>

              {result.metric || result.date_range || result.prior_period ? (
                <dl className="meta-list">
                  {result.metric ? (
                    <div>
                      <dt>Metric</dt>
                      <dd>
                        <code>{String(result.metric)}</code>
                      </dd>
                    </div>
                  ) : null}
                  {result.date_range &&
                  typeof result.date_range === "object" ? (
                    <div>
                      <dt>Current period</dt>
                      <dd>
                        {String(
                          (result.date_range as { start?: string }).start ?? ""
                        )}
                        {" → "}
                        {String(
                          (result.date_range as { end?: string }).end ?? ""
                        )}
                      </dd>
                    </div>
                  ) : null}
                  {result.prior_period &&
                  typeof result.prior_period === "object" ? (
                    <div>
                      <dt>Prior period</dt>
                      <dd>
                        {String(
                          (result.prior_period as { start?: string }).start
                        )}
                        {" → "}
                        {String(
                          (result.prior_period as { end?: string }).end
                        )}
                      </dd>
                    </div>
                  ) : null}
                </dl>
              ) : null}

              <div className="story-columns">
                <div className="story-col">
                  <h3>Facts</h3>
                  {Array.isArray(result.facts) && result.facts.length > 0 ? (
                    <ul className="summary-list">
                      {result.facts.map((fact, idx) => {
                        const f = fact as {
                          text?: string;
                          claim?: { label?: string; metric_code?: string };
                        };
                        return (
                          <li key={idx}>
                            {f.text}
                            {f.claim ? (
                              <span className="muted small">
                                {" "}
                                · linked:{" "}
                                {f.claim.label ?? f.claim.metric_code}
                              </span>
                            ) : null}
                          </li>
                        );
                      })}
                    </ul>
                  ) : (
                    <p className="muted small">No facts retrieved.</p>
                  )}
                </div>
                <div className="story-col hypotheses">
                  <h3>Hypotheses (not certified)</h3>
                  {Array.isArray(result.hypotheses) &&
                  result.hypotheses.length > 0 ? (
                    <ul className="summary-list">
                      {result.hypotheses.map((h, idx) => {
                        const item = h as { text?: string };
                        return <li key={idx}>{item.text}</li>;
                      })}
                    </ul>
                  ) : (
                    <p className="muted small">No hypotheses.</p>
                  )}
                </div>
              </div>

              {Array.isArray(result.dimensions) &&
              result.dimensions.length > 0 ? (
                <>
                  <h3 className="ai-sub">Dimensions that may explain it</h3>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Dimension</th>
                          <th>Prior</th>
                          <th>Current</th>
                          <th>Δ</th>
                          <th>Claim link</th>
                        </tr>
                      </thead>
                      <tbody>
                        {result.dimensions.map((d, idx) => {
                          const row = d as {
                            dimension_key?: string;
                            prior_value?: number;
                            current_value?: number;
                            delta?: number;
                            claim?: { label?: string };
                          };
                          return (
                            <tr key={idx}>
                              <td>{row.dimension_key}</td>
                              <td>{row.prior_value}</td>
                              <td>{row.current_value}</td>
                              <td>{row.delta}</td>
                              <td className="muted small">
                                {row.claim?.label ?? "—"}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </>
              ) : null}

              {Array.isArray(result.investigate_next) &&
              result.investigate_next.length > 0 ? (
                <>
                  <h3 className="ai-sub">Investigate next</h3>
                  <ol className="investigate-list">
                    {result.investigate_next.map((item, idx) => (
                      <li key={idx}>{String(item)}</li>
                    ))}
                  </ol>
                </>
              ) : null}
            </div>
          ) : (
            <>
              {tab === "ask" && (
                <p className="ai-lead">{String(result.answer)}</p>
              )}
              {tab === "weekly" && (
                <p className="ai-lead">{String(result.summary)}</p>
              )}

              {result.metric || result.date_range ? (
                <dl className="meta-list">
                  {result.metric ? (
                    <div>
                      <dt>Metric</dt>
                      <dd>
                        <code>{String(result.metric)}</code>
                      </dd>
                    </div>
                  ) : null}
                  {result.date_range &&
                  typeof result.date_range === "object" ? (
                    <div>
                      <dt>Date range</dt>
                      <dd>
                        {String(
                          (result.date_range as { start?: string }).start ?? ""
                        )}
                        {" → "}
                        {String(
                          (result.date_range as { end?: string }).end ?? ""
                        )}
                      </dd>
                    </div>
                  ) : null}
                  {result.current_period &&
                  typeof result.current_period === "object" ? (
                    <div>
                      <dt>Current period</dt>
                      <dd>
                        {String(
                          (result.current_period as { start?: string }).start
                        )}
                        {" → "}
                        {String(
                          (result.current_period as { end?: string }).end
                        )}
                      </dd>
                    </div>
                  ) : null}
                  {result.prior_period &&
                  typeof result.prior_period === "object" ? (
                    <div>
                      <dt>Prior period</dt>
                      <dd>
                        {String(
                          (result.prior_period as { start?: string }).start
                        )}
                        {" → "}
                        {String(
                          (result.prior_period as { end?: string }).end
                        )}
                      </dd>
                    </div>
                  ) : null}
                </dl>
              ) : null}

              {Array.isArray(result.facts) && result.facts.length > 0 ? (
                <>
                  <h3 className="ai-sub">Facts</h3>
                  <ul className="summary-list">
                    {result.facts.map((fact, idx) => {
                      const f = fact as {
                        text?: string;
                        claim?: { label?: string; metric_code?: string };
                      };
                      return (
                        <li key={idx}>
                          {f.text}
                          {f.claim ? (
                            <span className="muted small">
                              {" "}
                              · linked:{" "}
                              {f.claim.label ?? f.claim.metric_code}
                            </span>
                          ) : null}
                        </li>
                      );
                    })}
                  </ul>
                </>
              ) : null}

              {Array.isArray(result.hypotheses) &&
              result.hypotheses.length > 0 ? (
                <>
                  <h3 className="ai-sub">Hypotheses</h3>
                  <ul className="summary-list">
                    {result.hypotheses.map((h, idx) => {
                      const item = h as { text?: string };
                      return <li key={idx}>{item.text}</li>;
                    })}
                  </ul>
                </>
              ) : null}
            </>
          )}

          {response?.explanation ? (
            <p className="muted small">{response.explanation}</p>
          ) : null}

          {response?.sources?.length ? (
            <p className="muted small">
              Sources:{" "}
              {response.sources.map((s) => s.label).join(" · ")}
            </p>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
