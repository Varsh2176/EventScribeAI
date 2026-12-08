import React, { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  UploadCloud,
  CheckCircle2,
  AlertTriangle,
  Search,
  Sparkles,
  Trash2,
  BarChart3,
  FileText,
  ShieldCheck,
  Wand2,
} from "lucide-react";
import { api } from "../api/client";
import ReadinessMeter from "../components/ReadinessMeter";

const STEPS = [
  { id: "upload", label: "1. Upload & RAG Index" },
  { id: "verify", label: "2. Verification Center" },
  { id: "analytics", label: "3. Analytics & Charts" },
  { id: "generate", label: "4. Template & Generate" },
];

export default function WorkspacePage({ notify }) {
  const { eventId } = useParams();
  const navigate = useNavigate();
  const fileInputRef = useRef(null);

  const [step, setStep] = useState("upload");
  const [event, setEvent] = useState(null);
  const [docs, setDocs] = useState([]);
  const [verification, setVerification] = useState({ facts: [], contradictions: [], readiness: null });
  const [templates, setTemplates] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);

  // RAG search state
  const [ragQuery, setRagQuery] = useState("");
  const [ragResults, setRagResults] = useState([]);
  const [embeddingMode, setEmbeddingMode] = useState("");

  // Add manual fact state
  const [newFact, setNewFact] = useState({ field_key: "speaker", field_label: "Speaker / Resource Person", value: "" });

  // Generation state
  const [selectedTpl, setSelectedTpl] = useState("");
  const [writingStyle, setWritingStyle] = useState("academic");
  const [reportLength, setReportLength] = useState("standard");
  const [deliverableType, setDeliverableType] = useState("full_report");
  const [customInstructions, setCustomInstructions] = useState("");
  const [generating, setGenerating] = useState(false);

  const loadWorkspace = async () => {
    setLoading(true);
    setLoadError("");
    try {
      const [evRes, docRes, verRes, tplRes, setRes] = await Promise.all([
        api.getEvent(eventId),
        api.listDocuments(eventId),
        api.getVerification(eventId),
        api.recommendTemplates(eventId),
        api.getSettings().catch(() => ({})),
      ]);
      setEvent(evRes.event);
      setDocs(docRes.documents || []);
      setVerification(verRes);
      if (setRes?.embedding_mode) setEmbeddingMode(setRes.embedding_mode);
      const tpls = tplRes.templates || [];
      setTemplates(tpls);
      const chosen = tpls.find((tpl) => tpl.previously_selected) || tpls[0];
      if (chosen && !selectedTpl) {
        setSelectedTpl(chosen.id);
        setWritingStyle(chosen.writing_style || "academic");
        setReportLength(chosen.default_length || "standard");
      }
    } catch (err) {
      setLoadError(err.message);
      notify(err.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadWorkspace();
  }, [eventId]);

  const handleFiles = async (fileList) => {
    const files = Array.from(fileList || []);
    if (!files.length) return;
    setUploading(true);
    try {
      const res = await api.uploadDocuments(eventId, files);
      const dups = (res.uploaded || []).filter((u) => u.is_duplicate).length;
      notify(
        `Processed ${res.uploaded.length} file(s)${dups ? ` (${dups} duplicate skipped)` : ""}. Readiness: ${
          res.readiness?.readiness_score ?? 0
        }%`
      );
      await loadWorkspace();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteDoc = async (docId) => {
    try {
      await api.deleteDocument(docId);
      notify("Document removed and FAISS index rebuilt.");
      loadWorkspace();
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const handleSearchRag = async (e) => {
    e.preventDefault();
    if (!ragQuery.trim()) return;
    try {
      const res = await api.searchEvidence(eventId, ragQuery);
      setRagResults(res.results || []);
      if (res.embedding_mode) setEmbeddingMode(res.embedding_mode);
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const handleCategoryChange = async (docId, newCategory) => {
    try {
      const res = await api.updateDocumentCategory(docId, newCategory);
      notify(`Updated category to "${newCategory}" and recomputed analytics & readiness (${res.readiness?.readiness_score ?? 0}%).`);
      await loadWorkspace();
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const handleReprocessAll = async () => {
    try {
      const res = await api.reprocessDocuments(eventId);
      notify(`Re-classified ${res.reprocessed} document(s) and updated facts & analytics.`);
      await loadWorkspace();
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const handleUpdateFact = async (factId, value, status) => {
    try {
      const res = await api.updateFact(factId, { value, status });
      setVerification(res);
      notify(`Fact marked as ${status}.`);
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const handleAddFact = async (e) => {
    e.preventDefault();
    if (!newFact.value.trim()) return;
    try {
      const res = await api.addFact(eventId, newFact);
      setVerification(res);
      setNewFact((prev) => ({ ...prev, value: "" }));
      notify("Verified fact added.");
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const handleResolveContradiction = async (cid, value) => {
    try {
      const res = await api.resolveContradiction(cid, value);
      setVerification(res);
      notify("Contradiction resolved.");
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const handleGenerate = async () => {
    if (!selectedTpl) {
      notify("Please choose a report template.", "error");
      return;
    }
    setGenerating(true);
    try {
      const res = await api.generateReport({
        event_id: eventId,
        template_id: selectedTpl,
        writing_style: writingStyle,
        report_length: reportLength,
        deliverable_type: deliverableType,
        custom_instructions: customInstructions,
      });
      notify("Report generated! Opening interactive editor.");
      navigate(`/reports/${res.report.id}`);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setGenerating(false);
    }
  };

  if (loading && !event) {
    return <div className="card">Loading event workspace...</div>;
  }
  if (!event) {
    return (
      <div className="card">
        <p style={{ marginTop: 0 }}>{loadError || "Event not found."}</p>
        {loadError ? <button type="button" className="btn btn-secondary" onClick={loadWorkspace}>Try again</button> : null}
      </div>
    );
  }

  const analytics = event.analytics || {};
  const att = analytics.attendance;
  const fb = analytics.feedback;
  const timeline = analytics.timeline || [];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
        <div>
          <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 4 }}>
            <span className="badge badge-info">{event.category.replace("_", " ")}</span>
            <span style={{ fontSize: 12.5, color: "var(--text-muted)" }}>
              {event.event_date || "Date pending"} · {event.venue || "Venue pending"}
            </span>
          </div>
          <h1 style={{ margin: 0, fontSize: 21, fontWeight: 700 }}>{event.title}</h1>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          {event.reports?.length > 0 && (
            <Link to={`/reports/${event.reports[0].id}`} className="btn btn-secondary">
              <FileText size={15} /> Latest Report
            </Link>
          )}
          <button type="button" className="btn btn-primary" onClick={() => setStep("generate")}>
            <Wand2 size={15} /> Generate Report
          </button>
        </div>
      </div>

      <div className="stepper">
        {STEPS.map((s) => (
          <button
            key={s.id}
            type="button"
            className={`step-pill ${step === s.id ? "active" : ""}`}
            onClick={() => setStep(s.id)}
          >
            {s.label}
          </button>
        ))}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "minmax(0, 1fr) 320px", gap: 18, alignItems: "start" }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {step === "upload" && (
            <>
              <div className="card">
                <div className="card-header">
                  <h3 className="card-title">Upload Event Documents &amp; Photos</h3>
                  <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
                    PDF, DOCX, TXT, CSV/XLSX, JPG/PNG
                  </span>
                </div>

                <div
                  className={`dropzone ${dragging ? "dragging" : ""}`}
                  onClick={() => fileInputRef.current?.click()}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragging(true);
                  }}
                  onDragLeave={() => setDragging(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setDragging(false);
                    handleFiles(e.dataTransfer.files);
                  }}
                >
                  <UploadCloud size={32} color="var(--brand-accent)" style={{ marginBottom: 8 }} />
                  <div style={{ fontWeight: 600, fontSize: 14.5 }}>
                    {uploading ? "Extracting text, classifying & indexing FAISS..." : "Drag & drop files here or click to browse"}
                  </div>
                  <div style={{ fontSize: 12.5, color: "var(--text-muted)", marginTop: 4 }}>
                    Automatically detects duplicates, masks PII before cloud AI calls, and computes attendance/feedback stats.
                  </div>
                  <input
                    ref={fileInputRef}
                    type="file"
                    multiple
                    accept=".pdf,.docx,.txt,.md,.csv,.xlsx,.xls,.jpg,.jpeg,.png,.webp"
                    style={{ display: "none" }}
                    onChange={(e) => handleFiles(e.target.files)}
                  />
                </div>

                {docs.length > 0 && (
                  <div className="table-wrap" style={{ marginTop: 16 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                      <span style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
                        Correct any document category inline — analytics &amp; readiness update immediately.
                      </span>
                      <button type="button" className="btn btn-secondary btn-sm" onClick={handleReprocessAll}>
                        Re-run Classification &amp; Extraction
                      </button>
                    </div>
                    <table className="data-table">
                      <thead>
                        <tr>
                          <th>Filename</th>
                          <th>Document Category</th>
                          <th>Status</th>
                          <th>Size</th>
                          <th></th>
                        </tr>
                      </thead>
                      <tbody>
                        {docs.map((d) => (
                          <tr key={d.id}>
                            <td style={{ fontWeight: 600 }}>{d.filename}</td>
                            <td>
                              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                                <select
                                  className="select"
                                  style={{ padding: "4px 8px", fontSize: 12.5, width: 165 }}
                                  value={d.doc_category}
                                  onChange={(e) => handleCategoryChange(d.id, e.target.value)}
                                >
                                  <option value="brochure_brief">brochure_brief</option>
                                  <option value="attendance">attendance</option>
                                  <option value="feedback">feedback</option>
                                  <option value="schedule">schedule</option>
                                  <option value="speaker_bio">speaker_bio</option>
                                  <option value="certificate_list">certificate_list</option>
                                  <option value="photo">photo</option>
                                  <option value="general">general</option>
                                </select>
                                <span className="badge badge-neutral">{Math.round(d.classification_confidence * 100)}%</span>
                              </div>
                            </td>
                            <td>
                              {d.is_duplicate ? (
                                <span className="badge badge-warn">Duplicate of {d.duplicate_of}</span>
                              ) : (
                                <span className="badge badge-success">
                                  Indexed{d.masked_pii_count > 0 ? ` · ${d.masked_pii_count} PII masked` : ""}
                                </span>
                              )}
                            </td>
                            <td style={{ fontSize: 12, color: "var(--text-muted)" }}>
                              {d.page_count}p · {d.char_count} chars
                            </td>
                            <td>
                              <button
                                type="button"
                                className="btn btn-danger btn-sm"
                                onClick={() => handleDeleteDoc(d.id)}
                                title="Remove file"
                              >
                                <Trash2 size={13} />
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              <div className="card">
                <div className="card-header">
                  <h3 className="card-title">RAG Evidence Retrieval Test (FAISS)</h3>
                  {embeddingMode && (
                    <span className={`badge ${embeddingMode.includes("sentence-transformers") ? "badge-success" : "badge-warn"}`}>
                      {embeddingMode.includes("sentence-transformers") ? "HF Embeddings Active" : "Deterministic Fallback"}: {embeddingMode}
                    </span>
                  )}
                </div>
                <form onSubmit={handleSearchRag} style={{ display: "flex", gap: 8 }}>
                  <input
                    className="input"
                    placeholder="Search indexed documents (e.g., speaker, objectives, attendance, lab schedule)..."
                    value={ragQuery}
                    onChange={(e) => setRagQuery(e.target.value)}
                  />
                  <button type="submit" className="btn btn-secondary">
                    <Search size={15} /> Retrieve
                  </button>
                </form>
                {ragResults.length > 0 && (
                  <div style={{ display: "flex", flexDirection: "column", gap: 10, marginTop: 14 }}>
                    {ragResults.map((r) => (
                      <div
                        key={r.id}
                        style={{
                          padding: 12,
                          border: "1px solid var(--border-light)",
                          borderRadius: 8,
                          background: "#f8fafc",
                        }}
                      >
                        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 4 }}>
                          <strong>
                            {r.filename} · {r.page_or_row}
                          </strong>
                          <span className="badge badge-info">Similarity {r.score}</span>
                        </div>
                        <div style={{ fontSize: 13, color: "var(--text-secondary)" }}>{r.text}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}

          {step === "verify" && (
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Human-in-the-Loop Verification Center</h3>
                <span className="badge badge-info">
                  <ShieldCheck size={12} /> Approve facts before generation
                </span>
              </div>

              {(verification.contradictions || []).filter((c) => c.status === "open").length > 0 && (
                <div
                  style={{
                    background: "var(--status-error-bg)",
                    border: "1px solid #fca5a5",
                    borderRadius: 8,
                    padding: 14,
                    marginBottom: 16,
                  }}
                >
                  <div style={{ fontWeight: 700, color: "var(--status-error-text)", marginBottom: 8, display: "flex", alignItems: "center", gap: 6 }}>
                    <AlertTriangle size={16} /> Contradictions Detected — Choose Authoritative Value
                  </div>
                  {verification.contradictions
                    .filter((c) => c.status === "open")
                    .map((c) => (
                      <div key={c.id} style={{ background: "#fff", padding: 10, borderRadius: 6, marginBottom: 8 }}>
                        <div style={{ fontWeight: 600, fontSize: 13.5, marginBottom: 6 }}>{c.field_label}</div>
                        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                          {c.candidates.map((cand, idx) => (
                            <button
                              key={idx}
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => handleResolveContradiction(c.id, cand.value)}
                            >
                              Use "{cand.value}"
                            </button>
                          ))}
                        </div>
                      </div>
                    ))}
                </div>
              )}

              <form onSubmit={handleAddFact} style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 16 }}>
                <select
                  className="select"
                  style={{ width: 220 }}
                  value={newFact.field_key}
                  onChange={(e) => {
                    const map = {
                      speaker: "Speaker / Resource Person",
                      event_date: "Event Date",
                      venue: "Venue / Lab",
                      organizer_name: "Coordinator / Organizer",
                      objectives: "Learning Objectives",
                      duration: "Duration",
                    };
                    setNewFact({ ...newFact, field_key: e.target.value, field_label: map[e.target.value] || e.target.value });
                  }}
                >
                  <option value="speaker">Speaker / Resource Person</option>
                  <option value="event_date">Event Date</option>
                  <option value="venue">Venue / Lab</option>
                  <option value="organizer_name">Coordinator / Organizer</option>
                  <option value="objectives">Learning Objectives</option>
                  <option value="duration">Duration</option>
                </select>
                <input
                  className="input"
                  style={{ flex: 1, minWidth: 220 }}
                  placeholder="Enter missing verified value..."
                  value={newFact.value}
                  onChange={(e) => setNewFact({ ...newFact, value: e.target.value })}
                />
                <button type="submit" className="btn btn-primary">
                  Add Verified Fact
                </button>
              </form>

              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Field</th>
                      <th>Extracted Value</th>
                      <th>Source Quote</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(verification.facts || []).map((f) => (
                      <tr
                        key={f.id}
                        className={
                          f.status === "verified"
                            ? "fact-verified"
                            : f.status === "rejected"
                            ? "fact-rejected"
                            : f.value
                            ? "fact-pending"
                            : "fact-missing"
                        }
                      >
                        <td style={{ fontWeight: 600 }}>{f.field_label}</td>
                        <td>{f.value}</td>
                        <td style={{ fontSize: 12, color: "var(--text-muted)", maxWidth: 260 }}>
                          {f.source_filename ? `${f.source_filename}: ` : ""}
                          {f.source_quote}
                        </td>
                        <td>
                          <span
                            className={`badge ${
                              f.status === "verified"
                                ? "badge-success"
                                : f.status === "rejected"
                                ? "badge-error"
                                : "badge-info"
                            }`}
                          >
                            {f.status} ({Math.round(f.confidence * 100)}%)
                          </span>
                        </td>
                        <td>
                          <div style={{ display: "flex", gap: 6 }}>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => handleUpdateFact(f.id, f.value, "verified")}
                            >
                              <CheckCircle2 size={13} /> Verify
                            </button>
                            <button
                              type="button"
                              className="btn btn-danger btn-sm"
                              onClick={() => handleUpdateFact(f.id, f.value, "rejected")}
                            >
                              Reject
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {step === "analytics" && (
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              <div className="card">
                <div className="card-header">
                  <h3 className="card-title">Deterministic Python Analytics (Pandas + VADER)</h3>
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={async () => {
                      await api.computeAnalytics(eventId);
                      notify("Analytics recomputed.");
                      loadWorkspace();
                    }}
                  >
                    <BarChart3 size={14} /> Recompute
                  </button>
                </div>

                <div className="grid-2">
                  <div style={{ padding: 14, border: "1px solid var(--border-light)", borderRadius: 8 }}>
                    <h4 style={{ margin: "0 0 8px", fontSize: 14.5 }}>Attendance Statistics</h4>
                    {att ? (
                      <div style={{ fontSize: 13.5, display: "flex", flexDirection: "column", gap: 5 }}>
                        <div>Registered: <strong>{att.total_registered}</strong></div>
                        <div>Present: <strong>{att.present_count}</strong> ({att.attendance_rate_pct}%)</div>
                        <div>Absent: <strong>{att.absent_count}</strong></div>
                      </div>
                    ) : (
                      <p style={{ fontSize: 13, color: "var(--text-muted)" }}>
                        Upload an attendance CSV/XLSX file to compute verified statistics.
                      </p>
                    )}
                  </div>

                  <div style={{ padding: 14, border: "1px solid var(--border-light)", borderRadius: 8 }}>
                    <h4 style={{ margin: "0 0 8px", fontSize: 14.5 }}>Feedback Sentiment &amp; Rating</h4>
                    {fb ? (
                      <div style={{ fontSize: 13.5, display: "flex", flexDirection: "column", gap: 6 }}>
                        <div>Responses: <strong>{fb.response_count}</strong> · Avg Rating: <strong>{fb.average_rating ?? "N/A"} / {fb.rating_scale}</strong></div>
                        <div>
                          Sentiment: Positive <strong>{fb.sentiment_counts?.positive || 0}</strong> ({fb.sentiment_percentages?.positive || 0}%) · Neutral{" "}
                          <strong>{fb.sentiment_counts?.neutral || 0}</strong> ({fb.sentiment_percentages?.neutral || 0}%) · Negative{" "}
                          <strong>{fb.sentiment_counts?.negative || 0}</strong> ({fb.sentiment_percentages?.negative || 0}%)
                        </div>
                        {fb.rating_distribution && Object.keys(fb.rating_distribution).length > 0 && (
                          <div style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
                            Rating Distribution: {Object.entries(fb.rating_distribution).map(([k, v]) => `${k}★ (${v})`).join(" · ")}
                          </div>
                        )}
                        {fb.common_themes?.length > 0 && (
                          <div style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>
                            Common Themes: {fb.common_themes.map((t) => `${t.theme} (${t.mentions})`).join(", ")}
                          </div>
                        )}
                      </div>
                    ) : (
                      <p style={{ fontSize: 13, color: "var(--text-muted)" }}>
                        Upload a feedback CSV/XLSX file to run local VADER sentiment analysis.
                      </p>
                    )}
                  </div>
                </div>

                {analytics.charts?.length > 0 && (
                  <div className="grid-2" style={{ marginTop: 16 }}>
                    {analytics.charts.map((ch) => (
                      <div key={ch.id} style={{ border: "1px solid var(--border-light)", borderRadius: 8, padding: 10 }}>
                        <img src={api.getAssetUrl(ch.path)} alt={ch.title} style={{ width: "100%", borderRadius: 6 }} />
                      </div>
                    ))}
                  </div>
                )}

                {timeline.length > 0 && (
                  <div style={{ marginTop: 16 }}>
                    <h4 style={{ margin: "0 0 8px", fontSize: 14.5 }}>Extracted Event Timeline</h4>
                    <div className="table-wrap">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>Time</th>
                            <th>Activity</th>
                            <th>Source</th>
                          </tr>
                        </thead>
                        <tbody>
                          {timeline.map((t, idx) => (
                            <tr key={idx}>
                              <td style={{ whiteSpace: "nowrap", fontWeight: 600 }}>{t.time}</td>
                              <td>{t.activity}</td>
                              <td style={{ fontSize: 12, color: "var(--text-muted)" }}>{t.source}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {step === "generate" && (
            <div className="card">
              <div className="card-header">
                <h3 className="card-title">Smart Template Recommendations &amp; Generation</h3>
              </div>

              <div className="grid-2" style={{ marginBottom: 16 }}>
                {templates.map((tpl) => {
                  const selected = tpl.id === selectedTpl;
                  return (
                    <div
                      key={tpl.id}
                      onClick={() => {
                        setSelectedTpl(tpl.id);
                        setWritingStyle(tpl.writing_style);
                        setReportLength(tpl.default_length);
                        api.selectTemplate(eventId, tpl.id).catch(() => {});
                      }}
                      style={{
                        border: selected ? "2px solid var(--brand-primary)" : "1px solid var(--border-light)",
                        background: selected ? "var(--brand-tint)" : "#fff",
                        borderRadius: 10,
                        padding: 14,
                        cursor: "pointer",
                      }}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", gap: 8, marginBottom: 6 }}>
                        <strong style={{ fontSize: 14.5 }}>{tpl.name}</strong>
                        {tpl.previously_selected && <span className="badge badge-info">Previously selected</span>}
                      </div>
                      <p style={{ margin: "0 0 8px", fontSize: 12.5, color: "var(--text-secondary)" }}>
                        {tpl.description}
                      </p>
                      <div style={{ fontSize: 11.5, color: "var(--brand-primary)" }}>
                        {(tpl.recommendation_reasons || []).join(" · ")}
                      </div>
                    </div>
                  );
                })}
              </div>

              <div className="grid-3">
                <div className="form-field">
                  <label>Writing Style</label>
                  <select className="select" value={writingStyle} onChange={(e) => setWritingStyle(e.target.value)}>
                    <option value="academic">Academic / Institutional</option>
                    <option value="technical">Technical / Engineering</option>
                    <option value="executive">Executive Summary Tone</option>
                  </select>
                </div>
                <div className="form-field">
                  <label>Report Length</label>
                  <select className="select" value={reportLength} onChange={(e) => setReportLength(e.target.value)}>
                    <option value="concise">Concise (2–3 pages)</option>
                    <option value="standard">Standard (5–8 pages)</option>
                    <option value="detailed">Detailed (10+ pages)</option>
                  </select>
                </div>
                <div className="form-field">
                  <label>Deliverable Type</label>
                  <select className="select" value={deliverableType} onChange={(e) => setDeliverableType(e.target.value)}>
                    <option value="full_report">Full Institutional Report</option>
                    <option value="executive_summary">Executive Summary Only</option>
                  </select>
                </div>
              </div>

              <div className="form-field">
                <label>Optional Focus Instructions</label>
                <input
                  className="input"
                  placeholder="e.g., Emphasize hands-on lab deliverables for NAAC Criterion 3..."
                  value={customInstructions}
                  onChange={(e) => setCustomInstructions(e.target.value)}
                />
              </div>

              <div style={{ display: "flex", justifyContent: "flex-end" }}>
                <button type="button" className="btn btn-primary" disabled={generating} onClick={handleGenerate}>
                  <Sparkles size={16} />
                  {generating ? "Retrieving Evidence & Generating Report..." : "Generate Evidence-Grounded Report"}
                </button>
              </div>
            </div>
          )}
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <ReadinessMeter readiness={verification.readiness} />
          <div className="card">
            <h4 style={{ margin: "0 0 8px", fontSize: 14 }}>Quick Jump</h4>
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setStep("upload")}>
                Upload &amp; RAG ({docs.length} files)
              </button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setStep("verify")}>
                Verification ({verification.facts?.length || 0} facts)
              </button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setStep("analytics")}>
                Analytics &amp; Charts
              </button>
              <button type="button" className="btn btn-primary btn-sm" onClick={() => setStep("generate")}>
                Generate Report
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
