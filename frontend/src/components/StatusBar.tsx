import { useEffect, useState } from "react";
import { getHealth } from "../api/client";
import type { HealthResponse } from "../types/api";

function Dot({ status }: { status: string }) {
  const color =
    status === "ok"
      ? "var(--green)"
      : status === "degraded"
        ? "var(--yellow)"
        : "var(--red)";
  const shadow =
    status === "ok"
      ? "0 0 6px rgba(52,211,153,0.5)"
      : status === "degraded"
        ? "0 0 6px rgba(251,191,36,0.5)"
        : "none";

  return (
    <span
      style={{
        width: 7,
        height: 7,
        borderRadius: "50%",
        background: color,
        boxShadow: shadow,
        display: "inline-block",
      }}
    />
  );
}

export default function StatusBar() {
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    getHealth()
      .then(setHealth)
      .catch(() =>
        setHealth({
          status: "unavailable",
          database: "unavailable",
          clinicaltrials_api: "unavailable",
          pubmed_api: "unavailable",
        })
      );
  }, []);

  if (!health) return null;

  const items = [
    { label: "Database", status: health.database },
    { label: "ClinicalTrials.gov", status: health.clinicaltrials_api },
    { label: "PubMed", status: health.pubmed_api },
    { label: "Gemini AI", status: health.status === "ok" ? "ok" : "degraded" },
  ];

  return (
    <div className="status-bar">
      {items.map((item) => (
        <div key={item.label} className="status-dot">
          <Dot status={item.status} />
          {item.label}
        </div>
      ))}
    </div>
  );
}
