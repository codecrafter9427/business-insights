"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import {
  api,
  downloadWithAuth,
  type Dataset,
  type DatasetRow,
} from "@/lib/api";

export default function DatasetDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const [dataset, setDataset] = useState<Dataset | null>(null);
  const [rows, setRows] = useState<DatasetRow[]>([]);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const [d, r] = await Promise.all([
          api.getDataset(id),
          api.listDatasetRows(id, "?page_size=50"),
        ]);
        setDataset(d);
        setRows(r.items);
        setTotal(r.total);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load dataset");
      }
    })();
  }, [id]);

  return (
    <div className="page">
      <p className="muted small">
        <Link href="/datasets" className="link">
          ← Datasets
        </Link>
      </p>
      <header className="page-header">
        <div>
          <p className="eyebrow">Dataset</p>
          <h1>{dataset?.name ?? "…"}</h1>
          <p className="muted">{dataset?.description}</p>
        </div>
        {dataset ? (
          <button
            type="button"
            className="btn-primary"
            onClick={() =>
              void downloadWithAuth(
                api.exportDatasetCsvUrl(dataset.id),
                `${dataset.name.replace(/\s+/g, "_").toLowerCase()}.csv`
              )
            }
          >
            Export CSV
          </button>
        ) : null}
      </header>

      {error ? <p className="error">{error}</p> : null}
      <p className="muted small">
        Showing {rows.length} of {total} rows
      </p>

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
            {rows.map((r) => (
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
    </div>
  );
}
