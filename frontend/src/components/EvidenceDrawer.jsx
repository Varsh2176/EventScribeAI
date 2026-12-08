import React from "react";
import { FileSearch, X } from "lucide-react";

export default function EvidenceDrawer({ activeRef, onClose }) {
  if (!activeRef) return null;

  return (
    <div
      style={{
        background: "#f8fafc",
        border: "1px solid var(--border-medium)",
        borderRadius: 10,
        padding: 16,
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 7, fontWeight: 600, fontSize: 13.5 }}>
          <FileSearch size={16} color="var(--brand-accent)" />
          Source Evidence Passage
        </div>
        {onClose && (
          <button type="button" className="btn btn-secondary btn-sm" onClick={onClose}>
            <X size={14} />
          </button>
        )}
      </div>

      <div style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 8 }}>
        <strong>File:</strong> {activeRef.filename} · <strong>Locator:</strong>{" "}
        {activeRef.page_or_row || "Excerpt"}
      </div>

      <div
        style={{
          background: "#fff",
          border: "1px solid var(--border-light)",
          borderRadius: 8,
          padding: 12,
          fontSize: 13,
          lineHeight: 1.6,
          whiteSpace: "pre-wrap",
          color: "var(--text-primary)",
        }}
      >
        {activeRef.excerpt || activeRef.text}
      </div>
    </div>
  );
}
