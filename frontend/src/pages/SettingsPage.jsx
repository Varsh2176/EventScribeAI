import React, { useEffect, useRef, useState } from "react";
import { Save, Download, Upload, Cpu, Activity, CheckCircle2, Wifi, RefreshCw } from "lucide-react";
import { api } from "../api/client";

export default function SettingsPage({ notify, onSettingsChanged, user }) {
  const [data, setData] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [provider, setProvider] = useState("mock");
  const [model, setModel] = useState("openai/gpt-oss-120b");
  const [availableModels, setAvailableModels] = useState([]);
  const [apiKey, setApiKey] = useState("");
  const [ollamaUrl, setOllamaUrl] = useState("http://127.0.0.1:11434");
  const [ollamaModel, setOllamaModel] = useState("llama3.2:latest");
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState(null);

  const restoreRef = useRef(null);

  const loadSettings = async () => {
    setLoadError("");
    try {
      const res = await api.getSettings();
      setData(res);
      setProvider(res.llm_provider || "mock");
      setModel(res.groq_model || "openai/gpt-oss-120b");
      setAvailableModels(res.available_models || []);
      setOllamaUrl(res.ollama_base_url || "http://127.0.0.1:11434");
      setOllamaModel(res.ollama_model || "llama3.2:latest");
    } catch (err) {
      setLoadError(err.message);
      notify(err.message, "error");
    }
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        llm_provider: provider,
        groq_model: model,
        ollama_base_url: ollamaUrl,
        ollama_model: ollamaModel,
      };
      if (apiKey.trim()) payload.groq_api_key = apiKey.trim();
      const res = await api.updateSettings(payload);
      setData(res);
      setAvailableModels(res.available_models || []);
      setApiKey("");
      notify(`Provider settings saved (Active: ${res.llm_provider.toUpperCase()}).`);
      onSettingsChanged && onSettingsChanged(res.llm_provider);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setSaving(false);
    }
  };

  const handleTestConnection = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const res = await api.testConnection({
        provider,
        groq_api_key: apiKey.trim() || undefined,
        groq_model: model,
        ollama_base_url: ollamaUrl,
        ollama_model: ollamaModel,
      });
      setTestResult(res);
      if (res.available_models?.length) {
        setAvailableModels(res.available_models);
      }
      notify(res.message, res.ok ? "success" : "error");
    } catch (err) {
      setTestResult({ ok: false, message: err.message });
      notify(err.message, "error");
    } finally {
      setTesting(false);
    }
  };

  const handleRestoreBackup = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await api.restoreBackup(file);
      notify(`Workspace restored (${res.restored_files} files).`);
      loadSettings();
    } catch (err) {
      notify(err.message, "error");
    }
  };

  if (!data) {
    return (
      <div className="card">
        {loadError ? (
          <>
            <p style={{ marginTop: 0 }}>{loadError}</p>
            <button type="button" className="btn btn-secondary" onClick={loadSettings}>Try again</button>
          </>
        ) : (
          "Loading settings..."
        )}
      </div>
    );
  }
  const usage = data.ai_usage_summary || {};
  const ollama = data.ollama_status || {};

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div>
        <h1 style={{ margin: 0, fontSize: 28, fontWeight: 600 }}>Settings, AI Providers &amp; Backup</h1>
        <p style={{ margin: "4px 0 0", fontSize: 13.5, color: "var(--text-secondary)" }}>
          Configure GroqCloud API (primary AI), Ollama Local AI (free local Llama 3.2), or deterministic Mock Mode, test connectivity, and manage backups.
        </p>
      </div>

      <div className="grid-2">
        <form className="card" onSubmit={handleSave}>
          <div className="card-header">
            <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Cpu size={16} /> LLM Provider Configuration
            </h3>
            <span
              className={`badge ${
                provider === "groq" ? "badge-info" : provider === "ollama" ? "badge-success" : "badge-warn"
              }`}
            >
              {provider === "groq" ? "GroqCloud API" : provider === "ollama" ? "Ollama Local AI" : "Mock Mode"}
            </span>
          </div>

          <div className="form-field">
            <label>Active Provider</label>
            <select className="select" value={provider} onChange={(e) => setProvider(e.target.value)}>
              <option value="groq">GroqCloud API (Primary AI · Free Tier &amp; Fast Inference)</option>
              <option value="ollama">Ollama Local AI (Fallback · Free Local Llama 3.2)</option>
              <option value="mock">Mock Mode (Fallback · Deterministic · Stamped Output)</option>
            </select>
          </div>

          {provider === "groq" && (
            <>
              <div className="form-field">
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <label>GroqCloud Model ID ({data.models_source === "live_api" ? "Live API List" : "Free-Tier Defaults"})</label>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    style={{ padding: "2px 8px", fontSize: 11.5 }}
                    onClick={loadSettings}
                  >
                    <RefreshCw size={11} /> Refresh Models
                  </button>
                </div>
                <select className="select" value={model} onChange={(e) => setModel(e.target.value)}>
                  {availableModels.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="form-field">
                <label>
                  GroqCloud API Key (console.groq.com){" "}
                  {data.has_api_key ? `(Configured: ${data.masked_api_key})` : "(Not set — falls back to Mock if active)"}
                </label>
                <input
                  className="input"
                  type="password"
                  placeholder="Enter gsk_... key (stored securely in backend SQLite / .env)"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                />
              </div>
            </>
          )}

          {provider === "ollama" && (
            <div style={{ padding: 12, background: "#f8fafc", border: "1px solid var(--border-light)", borderRadius: 8, marginBottom: 14 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                <strong style={{ fontSize: 13 }}>Ollama Local Service Status</strong>
                <span className={`badge ${ollama.available ? "badge-success" : "badge-error"}`}>
                  {ollama.available ? "Running" : "Not Reachable"}
                </span>
              </div>
              <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 10 }}>
                {ollama.message}
                {ollama.models?.length > 0 && ` · Installed: ${ollama.models.join(", ")}`}
              </div>
              <div className="grid-2">
                <div className="form-field" style={{ marginBottom: 0 }}>
                  <label>Ollama URL</label>
                  <input className="input" value={ollamaUrl} onChange={(e) => setOllamaUrl(e.target.value)} />
                </div>
                <div className="form-field" style={{ marginBottom: 0 }}>
                  <label>Local Model</label>
                  {ollama.models?.length > 0 ? (
                    <select className="select" value={ollamaModel} onChange={(e) => setOllamaModel(e.target.value)}>
                      {ollama.models.map((m) => (
                        <option key={m} value={m}>{m}</option>
                      ))}
                    </select>
                  ) : (
                    <input className="input" value={ollamaModel} onChange={(e) => setOllamaModel(e.target.value)} />
                  )}
                </div>
              </div>
            </div>
          )}

          <div style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 14 }}>
            Active Embeddings: <code>{data.embedding_mode}</code> · PII regex masking runs before any GroqCloud API call.
          </div>

          {testResult && (
            <div
              className={`badge ${testResult.ok ? "badge-success" : "badge-error"}`}
              style={{ display: "flex", padding: "8px 12px", borderRadius: 6, marginBottom: 12 }}
            >
              <CheckCircle2 size={14} /> {testResult.message}
            </div>
          )}

          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              <Save size={15} /> {saving ? "Saving..." : "Save Provider Settings"}
            </button>
            <button type="button" className="btn btn-secondary" disabled={testing} onClick={handleTestConnection}>
              <Wifi size={15} /> {testing ? "Testing..." : "Test Connection"}
            </button>
          </div>
        </form>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div className="card">
            <div className="card-header">
              <h3 className="card-title" style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <Activity size={16} /> GroqCloud &amp; Local AI Usage Monitor
              </h3>
            </div>
            <div className="grid-2">
              <div>
                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>AI Calls (GroqCloud + Ollama)</div>
                <div style={{ fontSize: 22, fontWeight: 700 }}>{usage.total_calls || 0}</div>
              </div>
              <div>
                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Estimated Cloud Cost</div>
                <div style={{ fontSize: 22, fontWeight: 700 }}>${Number(usage.total_cost_usd || 0).toFixed(4)}</div>
              </div>
              <div>
                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Input Tokens</div>
                <div style={{ fontSize: 16, fontWeight: 600 }}>{usage.total_input_tokens || 0}</div>
              </div>
              <div>
                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Output Tokens</div>
                <div style={{ fontSize: 16, fontWeight: 600 }}>{usage.total_output_tokens || 0}</div>
              </div>
            </div>
          </div>

          <div className="card">
            <h3 className="card-title" style={{ marginBottom: 10 }}>Workspace Backup &amp; Restore</h3>
            <p style={{ margin: "0 0 12px", fontSize: 13, color: "var(--text-secondary)" }}>
              Export or restore your complete SQLite database, uploaded source files, and generated charts as a portable ZIP.
            </p>
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              <a href={api.backupUrl()} className="btn btn-secondary" download>
                <Download size={15} /> Download Workspace Backup (.zip)
              </a>
              <button type="button" className="btn btn-secondary" onClick={() => restoreRef.current?.click()}>
                <Upload size={15} /> Restore Backup
              </button>
              <input ref={restoreRef} type="file" accept=".zip" style={{ display: "none" }} onChange={handleRestoreBackup} />
            </div>
          </div>

          <div className="card">
            <h3 className="card-title" style={{ marginBottom: 8 }}>Account</h3>
            <p style={{ margin: 0, fontSize: 13, color: "var(--text-secondary)" }}>
              Signed in as {user?.name} ({user?.email}). Profile and password changes are on the Profile page.
              {user?.role !== "admin" ? " Full database backup stays with the administrator account." : ""}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
