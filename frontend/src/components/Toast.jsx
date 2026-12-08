import React from "react";
import { CheckCircle2, AlertCircle, X } from "lucide-react";

export default function Toast({ toast, onDismiss }) {
  if (!toast) return null;
  const isErr = toast.type === "error";
  return (
    <div
      role="status"
      style={{
        position: "fixed",
        bottom: 24,
        right: 24,
        zIndex: 100,
        display: "flex",
        alignItems: "center",
        gap: 10,
        padding: "12px 16px",
        borderRadius: 10,
        background: isErr ? "#991b1b" : "#02122f",
        color: "#f0ecdd",
        boxShadow: "0 10px 24px rgba(15, 23, 42, 0.25)",
        fontSize: 13.5,
        maxWidth: 420,
      }}
    >
      {isErr ? <AlertCircle size={18} /> : <CheckCircle2 size={18} color="#4ade80" />}
      <span style={{ flex: 1 }}>{toast.message}</span>
      <button
        type="button"
        onClick={onDismiss}
        style={{ background: "none", border: "none", color: "#f0ecdd", cursor: "pointer", padding: 2 }}
      >
        <X size={15} />
      </button>
    </div>
  );
}
