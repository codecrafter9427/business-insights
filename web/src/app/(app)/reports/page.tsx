"use client";

import { ComingSoon } from "@/components/ComingSoon";
import { downloadWithAuth, api } from "@/lib/api";

export default function ReportsPage() {
  return (
    <div className="page">
      <ComingSoon
        title="Saved reports"
        description="Saved filters and report builder polish are Coming Soon (M4). You can still export current metric values as CSV."
      />
      <button
        type="button"
        className="btn-primary"
        style={{ marginTop: "1rem" }}
        onClick={() =>
          void downloadWithAuth(api.exportMetricsCsvUrl(), "metrics.csv")
        }
      >
        Export metrics CSV
      </button>
    </div>
  );
}
