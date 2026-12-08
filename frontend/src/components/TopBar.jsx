import React from "react";
import { Menu, ShieldCheck, Cpu } from "lucide-react";

export default function TopBar({ title, providerMode, onToggleSidebar, rightSlot }) {
  return (
    <header className="topbar">
      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
        <button
          type="button"
          className="btn btn-secondary btn-sm mobile-menu-btn"
          onClick={onToggleSidebar}
          aria-label="Toggle navigation"
        >
          <Menu size={16} />
        </button>
        <h2 style={{ margin: 0, fontSize: 16, fontWeight: 600 }}>{title}</h2>
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <span
          className={`badge ${
            providerMode === "groq" ? "badge-info" : providerMode === "ollama" ? "badge-success" : "badge-warn"
          }`}
          title="Active report writer mode (configured in Settings)"
        >
          <Cpu size={12} />
          {providerMode === "groq"
            ? "GroqCloud AI Active"
            : providerMode === "ollama"
            ? "Ollama Local AI"
            : "Mock Mode (Free Local)"}
        </span>
        <span className="badge badge-success" title="PII masking & source traceability enabled">
          <ShieldCheck size={12} />
          Verified RAG
        </span>
        {rightSlot}
      </div>
    </header>
  );
}
