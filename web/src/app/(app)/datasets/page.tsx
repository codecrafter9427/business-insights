"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, downloadWithAuth, type Dataset } from "@/lib/api";

export default function DatasetsPage() {
  const [items, setItems] = useState<Dataset[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    void (async () => {
      try {
        const data = await api.listDatasets();
        setItems(data.items);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to load datasets");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  return (
    <div className="page">
      <header className="page-header">
        <div>
          <p className="eyebrow">Data</p>
          <h1>Datasets</h1>
          <p className="muted">
            Org-scoped seeded collections. Open a dataset for rows and CSV export.
          </p>
        </div>
      </header>

      {error ? <p className="error">{error}</p> : null}
      {loading ? <p className="muted">Loading…</p> : null}

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Rows</th>
              <th>Schema</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.map((d) => (
              <tr key={d.id}>
                <td>
                  <Link href={`/datasets/${d.id}`} className="link">
                    {d.name}
                  </Link>
                  {d.description ? (
                    <p className="muted small">{d.description}</p>
                  ) : null}
                </td>
                <td>{d.row_count}</td>
                <td>
                  <code className="small">{d.schema_fields.join(", ")}</code>
                </td>
                <td>
                  <button
                    type="button"
                    className="btn-ghost small-btn"
                    onClick={() =>
                      void downloadWithAuth(
                        api.exportDatasetCsvUrl(d.id),
                        `${d.name.replace(/\s+/g, "_").toLowerCase()}.csv`
                      )
                    }
                  >
                    CSV
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
