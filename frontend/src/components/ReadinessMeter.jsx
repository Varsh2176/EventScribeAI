import React from "react";
import { AlertTriangle, CheckCircle2 } from "lucide-react";

export default function ReadinessMeter({ readiness }) {
  if (!readiness) return null;
  const score = readiness.readiness_score ?? 0;
  const missing = readiness.missing_fields || [];
  const breakdown = readiness.breakdown || [];
  const color = score >= 80 ? "#1e6b3a" : score >= 55 ? "#b45309" : "#991b1b";

  return (
    <div className="card">
      <div className="card-header">
        <h3 className="card-title">Report Intelligence Center</h3>
        <span
          className={`badge ${score >= 80 ? "badge-success" : score >= 55 ? "badge-warn" : "badge-error"}`}
        >
          {score}/100 Readiness
        </span>
      </div>

      <div
        style={{
          height: 10,
          background: "#e2e8f0",
          borderRadius: 999,
          overflow: "hidden",
          marginBottom: 14,
        }}
      >
        <div
          style={{
            width: `${score}%`,
            height: "100%",
            background: color,
            transition: "width 0.3s ease",
          }}
        />
      </div>

      {breakdown.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: 14 }}>
          {breakdown.map((b) => (
            <div
              key={b.criterion}
              style={{
                display: "flex",
                justifyContent: "space-between",
                fontSize: 12.5,
                color: "var(--text-secondary)",
              }}
            >
              <span>{b.criterion}</span>
              <strong style={{ color: "var(--text-primary)" }}>
                {b.score}/{b.max}
              </strong>
            </div>
          ))}
        </div>
      )}

      {missing.length > 0 ? (
        <div
          style={{
            background: "var(--status-warn-bg)",
            border: "1px solid #fcd34d",
            borderRadius: 8,
            padding: "10px 12px",
          }}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 6,
              fontSize: 12.5,
              fontWeight: 600,
              color: "var(--status-warn-text)",
              marginBottom: 6,
            }}
          >
            <AlertTriangle size={14} />
            Missing Information ({missing.length})
          </div>
          <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12, color: "var(--status-warn-text)" }}>
            {missing.map((m) => (
              <li key={m.field_key}>{m.label}</li>
            ))}
          </ul>
        </div>
      ) : (
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 6,
            fontSize: 12.5,
            color: "var(--status-success-text)",
            fontWeight: 600,
          }}
        >
          <CheckCircle2 size={15} /> All required category fields are verified.
        </div>
      )}
    </div>
  );
}
