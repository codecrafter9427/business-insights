"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import { api, type Dataset, type ImportJob } from "@/lib/api";
import { getDemoUser } from "@/lib/auth";

type Step = "upload" | "map" | "preview" | "done";

export default function ImportsPage() {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [datasetId, setDatasetId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [job, setJob] = useState<ImportJob | null>(null);
  const [columnMap, setColumnMap] = useState<Record<string, string>>({});
  const [preview, setPreview] = useState<{
    valid_count: number;
    invalid_count: number;
    invalid_rows: Array<{ row_number: number; errors: string[] }>;
    preview_rows: unknown[];
  } | null>(null);
  const [summary, setSummary] = useState<Record<string, unknown> | null>(null);
  const [step, setStep] = useState<Step>("upload");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [canMutate, setCanMutate] = useState(false);

  useEffect(() => {
    const role = getDemoUser()?.role ?? "viewer";
    setCanMutate(role === "admin" || role === "analyst");
  }, []);

  const logicalFields = useMemo(() => {
    const ds = datasets.find((d) => d.id === datasetId);
    if (!ds) return ["period_date", "dimension_key"];
    const skip = new Set([
      "period",
      "channel",
      "category",
      "warehouse",
      "region",
      "bucket",
      "segment",
    ]);
    const measures = ds.schema_fields.filter((f) => !skip.has(f.toLowerCase()));
    return ["period_date", "dimension_key", ...measures];
  }, [datasets, datasetId]);

  useEffect(() => {
    void (async () => {
      try {
        const data = await api.listDatasets();
        setDatasets(data.items);
        if (data.items[0]) setDatasetId(data.items[0].id);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load datasets");
      }
    })();
  }, []);

  async function onUpload(e: FormEvent) {
    e.preventDefault();
    if (!file || !datasetId) return;
    setBusy(true);
    setError(null);
    try {
      const uploaded = await api.uploadImport(datasetId, file);
      setJob(uploaded);
      setColumnMap(uploaded.suggested_map ?? {});
      setStep("map");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  }

  async function onSaveMapping() {
    if (!job) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await api.setMapping(job.id, columnMap);
      setJob(updated);
      const result = await api.previewImport(job.id);
      setPreview(result);
      setStep("preview");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Preview failed");
    } finally {
      setBusy(false);
    }
  }

  async function onCommit() {
    if (!job) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.commitImport(job.id);
      setSummary(result.summary);
      setStep("done");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed");
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setJob(null);
    setPreview(null);
    setSummary(null);
    setFile(null);
    setStep("upload");
    setError(null);
  }

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Imports</p>
          <h1>CSV import wizard</h1>
          <p className="muted">
            Upload → map columns → preview/validation (invalid rows reported) →
            import summary.
          </p>
        </div>
      </header>

      {!canMutate ? (
        <p className="error">
          Viewer role is read-only. Sign in as analyst or admin to import.
        </p>
      ) : null}
      {error ? <p className="error">{error}</p> : null}

      <ol className="wizard-steps">
        <li className={step === "upload" ? "active" : ""}>1. Upload</li>
        <li className={step === "map" ? "active" : ""}>2. Map</li>
        <li className={step === "preview" ? "active" : ""}>3. Preview</li>
        <li className={step === "done" ? "active" : ""}>4. Summary</li>
      </ol>

      {step === "upload" && canMutate ? (
        <form className="panel form-grid" onSubmit={onUpload}>
          <label>
            Target dataset
            <select
              value={datasetId}
              onChange={(e) => setDatasetId(e.target.value)}
              required
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            CSV file
            <input
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              required
            />
          </label>
          <button className="btn-primary" type="submit" disabled={busy || !file}>
            {busy ? "Uploading…" : "Upload & continue"}
          </button>
        </form>
      ) : null}

      {step === "map" && job ? (
        <div className="panel">
          <p className="muted small">
            File: {job.source_filename} · Headers: {job.headers.join(", ")}
          </p>
          <div className="form-grid">
            {logicalFields.map((logical) => (
              <label key={logical}>
                {logical}
                <select
                  value={columnMap[logical] ?? ""}
                  onChange={(e) =>
                    setColumnMap((prev) => ({
                      ...prev,
                      [logical]: e.target.value,
                    }))
                  }
                >
                  <option value="">— skip —</option>
                  {job.headers.map((h) => (
                    <option key={h} value={h}>
                      {h}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          <div className="toolbar" style={{ marginTop: "1rem" }}>
            <button
              type="button"
              className="btn-primary"
              onClick={() => void onSaveMapping()}
              disabled={busy || !columnMap.period_date}
            >
              {busy ? "Validating…" : "Preview & validate"}
            </button>
          </div>
        </div>
      ) : null}

      {step === "preview" && preview ? (
        <div className="panel">
          <p>
            Valid rows: <strong>{preview.valid_count}</strong> · Invalid:{" "}
            <strong>{preview.invalid_count}</strong>
          </p>
          {preview.invalid_rows.length ? (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Row</th>
                    <th>Errors</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.invalid_rows.map((r) => (
                    <tr key={r.row_number}>
                      <td>{r.row_number}</td>
                      <td>{r.errors.join("; ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="muted">No invalid rows.</p>
          )}
          <div className="toolbar" style={{ marginTop: "1rem" }}>
            <button
              type="button"
              className="btn-primary"
              onClick={() => void onCommit()}
              disabled={busy || preview.valid_count === 0}
            >
              {busy ? "Importing…" : "Import valid rows"}
            </button>
          </div>
        </div>
      ) : null}

      {step === "done" && summary ? (
        <div className="panel">
          <h2>Import summary</h2>
          <ul className="summary-list">
            <li>Rows imported: {String(summary.rows_imported ?? 0)}</li>
            <li>Rows updated: {String(summary.rows_updated ?? 0)}</li>
            <li>Invalid rows skipped: {String(summary.invalid_rows ?? 0)}</li>
          </ul>
          <button type="button" className="btn-ghost" onClick={reset}>
            Import another file
          </button>
        </div>
      ) : null}
    </div>
  );
}
