import React, { useEffect, useMemo, useRef, useState } from "react";
import { useParams, Link } from "react-router-dom";
import {
  Save,
  Download,
  Eye,
  ArrowLeft,
  FileArchive,
  PanelLeft,
  PanelRight,
} from "lucide-react";
import { api } from "../api/client";
import EvidenceDrawer from "../components/EvidenceDrawer";

const FONTS = ["Times New Roman", "Arial", "Calibri", "Georgia", "Cambria"];

const DEFAULT_FORMAT = {
  theme: "institutional",
  font_family: "Times New Roman",
  font_size_pt: 12,
  text_color: "#1e293b",
  body_align: "justify",
  line_spacing: 1.15,
  space_after_pt: 8,
  page_size: "A4",
  orientation: "portrait",
  margin_top_in: 1,
  margin_bottom_in: 1,
  margin_left_in: 1,
  margin_right_in: 1,
  border: "none",
  border_color: "#1E3A5F",
  border_width_pt: 1.25,
  border_line: "solid",
  accent_color: "#1E3A5F",
  heading1_size_pt: 16,
  heading2_size_pt: 13,
  title_size_pt: 18,
  title_align: "center",
  header_institution: "",
  header_department: "",
  header_text: "",
  footer_text: "",
  show_page_numbers: true,
  page_number_align: "center",
};

function withFormat(model) {
  const branding = model?.branding || {};
  return {
    ...DEFAULT_FORMAT,
    accent_color: branding.primary_color || DEFAULT_FORMAT.accent_color,
    header_institution: branding.institution_name || "",
    header_text: branding.header_text || "",
    footer_text: branding.footer_text || "",
    ...(model?.document_format || {}),
  };
}

function themePreset(id, current) {
  const base = { ...current, theme: id };
  if (id === "modern") return { ...base, font_family: "Calibri", font_size_pt: 11, body_align: "left", line_spacing: 1.15, accent_color: "#1E3A5F" };
  if (id === "minimal") return { ...base, font_family: "Georgia", font_size_pt: 12, body_align: "left", line_spacing: 1.5, border: "none", accent_color: "#334155" };
  if (id === "technical") return { ...base, font_family: "Cambria", font_size_pt: 11, body_align: "justify", line_spacing: 1.15, accent_color: "#0F4C5C" };
  return { ...base, font_family: "Times New Roman", font_size_pt: 12, body_align: "justify", line_spacing: 1.15, accent_color: "#1E3A5F", title_align: "center" };
}

function wrapSelection(el, before, after) {
  if (!el) return null;
  const start = el.selectionStart ?? 0;
  const end = el.selectionEnd ?? 0;
  const value = el.value;
  const selected = value.slice(start, end) || "text";
  const next = value.slice(0, start) + before + selected + after + value.slice(end);
  return { next, cursor: start + before.length + selected.length + after.length };
}

export default function ReportEditorPage({ notify }) {
  const { reportId } = useParams();
  const [report, setReport] = useState(null);
  const [docModel, setDocModel] = useState(null);
  const [mode, setMode] = useState("content");
  const [tab, setTab] = useState("format");
  const [activeId, setActiveId] = useState(null);
  const [activeRef, setActiveRef] = useState(null);
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [showOutline, setShowOutline] = useState(true);
  const [showInspector, setShowInspector] = useState(true);
  const [zoom, setZoom] = useState(1);
  const [regenNote, setRegenNote] = useState("");
  const [proposal, setProposal] = useState(null);
  const [busy, setBusy] = useState(false);
  const [showVersions, setShowVersions] = useState(false);
  const areaRefs = useRef({});

  const loadReport = async () => {
    try {
      const res = await api.getReport(reportId);
      const model = res.report.document_model;
      model.document_format = withFormat(model);
      setReport(res.report);
      setDocModel(model);
      setDirty(false);
      setActiveId((id) => id || model.sections?.[0]?.id || null);
    } catch (err) {
      notify(err.message, "error");
    }
  };

  useEffect(() => {
    loadReport();
  }, [reportId]);

  const fmt = docModel?.document_format || DEFAULT_FORMAT;
  const active = useMemo(
    () => (docModel?.sections || []).find((s) => s.id === activeId) || docModel?.sections?.[0],
    [docModel, activeId]
  );

  const patchFormat = (partial) => {
    setDocModel((prev) => ({ ...prev, document_format: { ...prev.document_format, ...partial } }));
    setDirty(true);
  };

  const patchSection = (id, partial, markReview = false) => {
    setDocModel((prev) => ({
      ...prev,
      sections: prev.sections.map((s) => (s.id === id ? { ...s, ...partial, ...(markReview ? { needs_reverify: true } : {}) } : s)),
    }));
    setDirty(true);
  };

  const handleSave = async (statusOverride = null) => {
    if (statusOverride === "final" && report?.missing_fields?.length > 0) {
      const ok = window.confirm(
        `This event still has ${report.missing_fields.length} missing verification item(s):\n` +
          report.missing_fields.join("\n") +
          "\n\nApprove as Final Report anyway?"
      );
      if (!ok) return;
    }
    let status = statusOverride || report.status;
    if (!statusOverride && report.status === "final" && dirty) status = "reviewed";
    setSaving(true);
    try {
      const res = await api.saveReport(reportId, {
        status,
        document_model: { ...docModel, document_format: fmt },
        change_note: statusOverride ? `Marked as ${statusOverride}` : "Edited in Report Editor",
      });
      const model = res.report.document_model;
      model.document_format = withFormat(model);
      setReport(res.report);
      setDocModel(model);
      setDirty(false);
      notify(status === "reviewed" && report.status === "final" ? "Saved. Approval was cleared because the report changed." : `Saved version v${res.report.current_version}.`);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setSaving(false);
    }
  };

  const requestRewrite = async (instruction) => {
    if (!active) return;
    setBusy(true);
    setTab("ai");
    try {
      const res = await api.regenerateSection(reportId, {
        section_id: active.id,
        instruction: instruction || regenNote,
        preview: true,
      });
      const preview = res.preview;
      if (!preview) {
        notify("The server applied the section immediately. Reload to see it.", "error");
        return;
      }
      setProposal({ ...preview, label: instruction || "Custom instruction" });
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusy(false);
    }
  };

  const acceptProposal = () => {
    if (!proposal) return;
    patchSection(proposal.section_id, {
      content: proposal.content,
      evidence_refs: proposal.evidence_refs || [],
      needs_reverify: false,
    });
    setProposal(null);
    notify("Replacement applied in the editor. Save the draft to keep it.");
  };

  const applyInline = (before, after) => {
    const el = areaRefs.current[active?.id];
    const wrapped = wrapSelection(el, before, after);
    if (!wrapped || !active) return;
    patchSection(active.id, { content: wrapped.next }, true);
  };

  const moveSection = (index, dir) => {
    setDocModel((prev) => {
      const sections = [...prev.sections];
      const next = index + dir;
      if (next < 0 || next >= sections.length) return prev;
      const [item] = sections.splice(index, 1);
      sections.splice(next, 0, item);
      return { ...prev, sections };
    });
    setDirty(true);
  };

  if (!report || !docModel) return <div className="card">Loading report editor...</div>;

  const pageStyle = {
    fontFamily: fmt.font_family,
    fontSize: `${fmt.font_size_pt}pt`,
    lineHeight: fmt.line_spacing,
    color: fmt.text_color,
    textAlign: fmt.body_align,
    transform: `scale(${zoom})`,
    transformOrigin: "top center",
    border: fmt.border === "page" ? `${fmt.border_width_pt}pt ${fmt.border_line} ${fmt.border_color}` : undefined,
    borderTop: fmt.border === "top" ? `${fmt.border_width_pt}pt ${fmt.border_line} ${fmt.border_color}` : undefined,
    borderBottom: fmt.border === "bottom" ? `${fmt.border_width_pt}pt ${fmt.border_line} ${fmt.border_color}` : undefined,
    padding: `${fmt.margin_top_in * 72}px ${fmt.margin_right_in * 72}px ${fmt.margin_bottom_in * 72}px ${fmt.margin_left_in * 72}px`,
  };

  const issues = [
    ...(report.missing_fields || []).map((item) => ({ kind: "Missing", text: item })),
    ...(docModel.sections || [])
      .filter((s) => s.needs_reverify)
      .map((s) => ({ kind: "Re-verify", text: `${s.title} was edited and its evidence should be checked again.` })),
    ...(docModel.sections || []).flatMap((s) => (s.missing_placeholders || []).map((p) => ({ kind: "Gap", text: `${s.title}: ${p}` }))),
  ];

  const previewMode = mode === "preview";

  return (
    <div className="editor-shell">
      <div className="editor-top">
        <div style={{ display: "flex", alignItems: "center", gap: 10, minWidth: 0 }}>
          <Link to={`/events/${report.event_id}`} className="btn btn-secondary btn-sm">
            <ArrowLeft size={14} /> Back to Workspace
          </Link>
          <div style={{ minWidth: 0 }}>
            <div className="editor-title" title={report.title}>{report.title}</div>
            <div className="editor-meta">
              <span className="badge badge-neutral">{report.status}</span>
              <span>v{report.current_version}</span>
              <span>{dirty ? "Unsaved changes" : "Saved"}</span>
              <span className={`badge ${report.is_mock ? "badge-warn" : "badge-info"}`}>{report.is_mock ? "MOCK OUTPUT" : report.model_used}</span>
            </div>
          </div>
        </div>
        <div className="editor-actions">
          <div style={{ display: "inline-flex", border: "1px solid var(--border-medium)", borderRadius: 6, overflow: "hidden" }}>
            {[
              ["content", "Content Editor"],
              ["format", "Format Studio"],
              ["preview", "Final Preview"],
            ].map(([id, label]) => (
              <button key={id} type="button" className={`btn btn-sm ${mode === id ? "btn-primary" : "btn-secondary"}`} style={{ border: "none", borderRadius: 0 }} onClick={() => setMode(id)}>
                {label}
              </button>
            ))}
          </div>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => setShowOutline((v) => !v)} title="Document outline">
            <PanelLeft size={14} />
          </button>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => setShowInspector((v) => !v)} title="Inspector">
            <PanelRight size={14} />
          </button>
          <button type="button" className="btn btn-primary btn-sm" disabled={saving} onClick={() => handleSave()}>
            <Save size={14} /> {saving ? "Saving..." : "Save Draft"}
          </button>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => setMode("preview")}>
            <Eye size={14} /> Preview
          </button>
          <a href={api.pdfUrl(reportId)} className="btn btn-secondary btn-sm"><Download size={14} /> PDF</a>
          <a href={api.docxUrl(reportId)} className="btn btn-secondary btn-sm"><Download size={14} /> DOCX</a>
          <a href={api.previewHtmlUrl(reportId)} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">HTML</a>
          <a href={api.zipUrl(report.event_id, reportId)} className="btn btn-secondary btn-sm"><FileArchive size={14} /> ZIP</a>
        </div>
      </div>

      {previewMode && (
        <div className="editor-top" style={{ background: "#f8fafc" }}>
          <div className="editor-actions">
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => setMode("content")}>Back to Editing</button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => setMode("format")}>Back to Formatting</button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => { setMode("content"); setTab("issues"); setShowInspector(true); }}>Review Issues</button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => handleSave("reviewed")}>Mark Reviewed</button>
            <button type="button" className="btn btn-primary btn-sm" onClick={() => handleSave("final")}>Approve Final Report</button>
          </div>
          <span style={{ fontSize: 12, color: "var(--text-muted)" }}>Exports use the last saved draft. Save before comparing a file with this page.</span>
        </div>
      )}

      <div className={`editor-workspace ${!showOutline || previewMode ? "outline-off" : ""} ${!showInspector || previewMode ? "inspector-off" : ""} ${previewMode ? "preview-only" : ""}`}>
        {showOutline && !previewMode && (
          <aside className="editor-side">
            <div style={{ fontSize: 12, fontWeight: 700, marginBottom: 8 }}>Document outline</div>
            <button type="button" className="outline-item" onClick={() => setActiveId(null)}>Cover page</button>
            {(docModel.sections || []).map((sec, idx) => (
              <div key={sec.id} style={{ display: "flex", gap: 4, alignItems: "center" }}>
                <button type="button" className={`outline-item ${sec.id === active?.id ? "active" : ""}`} onClick={() => setActiveId(sec.id)}>
                  {sec.needs_reverify ? "• " : sec.content?.trim() ? "✓ " : "○ "}
                  {sec.title}
                </button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => moveSection(idx, -1)} title="Move up">↑</button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => moveSection(idx, 1)} title="Move down">↓</button>
              </div>
            ))}
            <button type="button" className="outline-item" onClick={() => setActiveId("references")}>References</button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              style={{ marginTop: 8 }}
              onClick={() => {
                const id = `optional-${Date.now()}`;
                setDocModel((prev) => ({
                  ...prev,
                  sections: [...prev.sections, { id, title: "Additional notes", content: "", optional: true, evidence_refs: [], missing_placeholders: [] }],
                }));
                setActiveId(id);
                setDirty(true);
              }}
            >
              Add section
            </button>
          </aside>
        )}

        <div className="editor-canvas">
          {mode === "content" && (
            <div className="editor-actions" style={{ maxWidth: 760, margin: "0 auto 10px" }}>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => applyInline("**", "**")} title="Bold selected text">B</button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => applyInline("*", "*")} title="Italic selected text"><em>I</em></button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => applyInline("__", "__")} title="Underline selected text"><u>U</u></button>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setZoom((z) => Math.max(0.7, z - 0.1))}>−</button>
              <span style={{ fontSize: 12 }}>{Math.round(zoom * 100)}%</span>
              <button type="button" className="btn btn-secondary btn-sm" onClick={() => setZoom((z) => Math.min(1.4, z + 0.1))}>+</button>
            </div>
          )}
          <article className="a4-page" style={pageStyle}>
            <div style={{ textAlign: "center", fontSize: 9, color: "#64748b", marginBottom: 18 }}>
              {[fmt.header_institution, fmt.header_department, fmt.header_text].filter(Boolean).join(" · ")}
            </div>
            <h1 style={{ fontSize: `${fmt.title_size_pt}pt`, textAlign: fmt.title_align, color: fmt.accent_color }}>{docModel.title}</h1>
            {docModel.subtitle && <p style={{ textAlign: fmt.title_align }}>{docModel.subtitle}</p>}
            {docModel.mock_banner && <p style={{ background: "#fef3c7", padding: 8, fontSize: 12 }}>{docModel.mock_banner}</p>}
            {(docModel.sections || []).map((sec) => (
              <section key={sec.id} id={`sec-${sec.id}`} className={sec.id === active?.id ? "sec-focus" : ""} style={{ textAlign: sec.align || fmt.body_align }}>
                {mode === "content" ? (
                  <input
                    className="doc-input"
                    value={sec.title}
                    onChange={(e) => patchSection(sec.id, { title: e.target.value })}
                    onFocus={() => setActiveId(sec.id)}
                    style={{ fontWeight: 700, fontSize: `${fmt.heading1_size_pt}pt`, color: fmt.accent_color, marginTop: 16 }}
                  />
                ) : (
                  <h2 style={{ fontSize: `${fmt.heading1_size_pt}pt`, color: fmt.accent_color }}>{sec.title}</h2>
                )}
                {mode === "content" ? (
                  <textarea
                    className="doc-input"
                    ref={(node) => {
                      areaRefs.current[sec.id] = node;
                    }}
                    value={sec.content}
                    onChange={(e) => patchSection(sec.id, { content: e.target.value }, true)}
                    onFocus={() => {
                      setActiveId(sec.id);
                      setActiveRef(sec.evidence_refs?.[0] || null);
                    }}
                  />
                ) : (
                  <div style={{ whiteSpace: "pre-wrap" }}>{sec.content}</div>
                )}
                {sec.optional && mode === "content" && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => {
                      setDocModel((prev) => ({ ...prev, sections: prev.sections.filter((s) => s.id !== sec.id) }));
                      setDirty(true);
                    }}
                  >
                    Remove section
                  </button>
                )}
              </section>
            ))}
            <p style={{ textAlign: fmt.page_number_align, fontSize: 9, color: "#64748b", marginTop: 28 }}>
              {fmt.footer_text} {fmt.show_page_numbers ? " · Page numbers on export" : ""}
            </p>
          </article>
        </div>

        {showInspector && !previewMode && (
          <aside className="editor-side right">
            <div style={{ display: "flex", gap: 4, flexWrap: "wrap", marginBottom: 10 }}>
              {[
                ["format", "Format"],
                ["ai", "AI Assist"],
                ["evidence", "Evidence"],
                ["issues", "Issues"],
              ].map(([id, label]) => (
                <button key={id} type="button" className={`btn btn-sm ${tab === id ? "btn-primary" : "btn-secondary"}`} onClick={() => setTab(id)}>
                  {label}
                </button>
              ))}
            </div>

            {tab === "format" && (
              <div>
                <p style={{ fontSize: 12, color: "var(--text-muted)" }}>
                  Font, color, alignment, spacing, margins, and borders apply to the document and are stored with the report. A section alignment is kept when the document font changes. Bold, italic, and underline apply to the selected text.
                </p>
                <details className="format-block">
                  <summary>Document theme</summary>
                  {[["institutional", "Institutional Classic"], ["modern", "Modern Academic"], ["minimal", "Minimal Professional"], ["technical", "Formal Technical"]].map(([id, label]) => (
                    <button key={id} type="button" className="btn btn-secondary btn-sm" style={{ margin: 4 }} onClick={() => patchFormat(themePreset(id, fmt))}>{label}</button>
                  ))}
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => patchFormat(themePreset("institutional", withFormat({ branding: docModel.branding })))}>Reset to template defaults</button>
                </details>
                <details className="format-block" open>
                  <summary>Text</summary>
                  <label style={{ fontSize: 12 }}>Font</label>
                  <select className="input" value={fmt.font_family} onChange={(e) => patchFormat({ font_family: e.target.value })}>
                    {FONTS.map((f) => <option key={f}>{f}</option>)}
                  </select>
                  <label style={{ fontSize: 12 }}>Size</label>
                  <input className="input" type="number" min="9" max="18" value={fmt.font_size_pt} onChange={(e) => patchFormat({ font_size_pt: Number(e.target.value) })} />
                  <label style={{ fontSize: 12 }}>Text color</label>
                  <input className="input" type="color" value={fmt.text_color} onChange={(e) => patchFormat({ text_color: e.target.value })} />
                </details>
                <details className="format-block">
                  <summary>Paragraph</summary>
                  <select className="input" value={fmt.body_align} onChange={(e) => patchFormat({ body_align: e.target.value })}>
                    <option value="left">Left</option>
                    <option value="center">Center</option>
                    <option value="right">Right</option>
                    <option value="justify">Justify</option>
                  </select>
                  <label style={{ fontSize: 12 }}>Line spacing</label>
                  <select className="input" value={String(fmt.line_spacing)} onChange={(e) => patchFormat({ line_spacing: Number(e.target.value) })}>
                    {[1, 1.15, 1.5, 2].map((n) => <option key={n} value={n}>{n}</option>)}
                  </select>
                  {active && (
                    <>
                      <label style={{ fontSize: 12 }}>Current section alignment</label>
                      <select className="input" value={active.align || ""} onChange={(e) => patchSection(active.id, { align: e.target.value || null })}>
                        <option value="">Use document alignment</option>
                        <option value="left">Left</option>
                        <option value="center">Center</option>
                        <option value="right">Right</option>
                        <option value="justify">Justify</option>
                      </select>
                    </>
                  )}
                </details>
                <details className="format-block">
                  <summary>Page</summary>
                  <select className="input" value={fmt.page_size} onChange={(e) => patchFormat({ page_size: e.target.value })}>
                    <option>A4</option>
                    <option>Letter</option>
                  </select>
                  <select className="input" value={fmt.orientation} onChange={(e) => patchFormat({ orientation: e.target.value })}>
                    <option value="portrait">Portrait</option>
                    <option value="landscape">Landscape</option>
                  </select>
                  <div style={{ display: "flex", gap: 4, margin: "6px 0" }}>
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => patchFormat({ margin_top_in: 1, margin_bottom_in: 1, margin_left_in: 1, margin_right_in: 1 })}>Normal</button>
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => patchFormat({ margin_top_in: 0.5, margin_bottom_in: 0.5, margin_left_in: 0.5, margin_right_in: 0.5 })}>Narrow</button>
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => patchFormat({ margin_top_in: 1.25, margin_bottom_in: 1.25, margin_left_in: 1.25, margin_right_in: 1.25 })}>Wide</button>
                  </div>
                  {["margin_top_in", "margin_bottom_in", "margin_left_in", "margin_right_in"].map((key) => (
                    <input key={key} className="input" type="number" step="0.05" min="0.4" max="1.75" value={fmt[key]} title={key} onChange={(e) => patchFormat({ [key]: Number(e.target.value) })} />
                  ))}
                </details>
                <details className="format-block">
                  <summary>Border and accent</summary>
                  <select className="input" value={fmt.border} onChange={(e) => patchFormat({ border: e.target.value })}>
                    <option value="none">No border</option>
                    <option value="page">Full page border</option>
                    <option value="top">Top rule</option>
                    <option value="bottom">Bottom rule</option>
                  </select>
                  <select className="input" value={fmt.border_line} onChange={(e) => patchFormat({ border_line: e.target.value })}>
                    <option value="solid">Solid</option>
                    <option value="dashed">Dashed</option>
                    <option value="double">Double</option>
                  </select>
                  <input className="input" type="color" value={fmt.border_color} onChange={(e) => patchFormat({ border_color: e.target.value })} />
                  <label style={{ fontSize: 12 }}>Accent</label>
                  <input className="input" type="color" value={fmt.accent_color} onChange={(e) => patchFormat({ accent_color: e.target.value })} />
                </details>
                <details className="format-block">
                  <summary>Header and footer</summary>
                  <input className="input" placeholder="Institution" value={fmt.header_institution} onChange={(e) => patchFormat({ header_institution: e.target.value })} />
                  <input className="input" placeholder="Department" value={fmt.header_department} onChange={(e) => patchFormat({ header_department: e.target.value })} />
                  <input className="input" placeholder="Header text" value={fmt.header_text} onChange={(e) => patchFormat({ header_text: e.target.value })} />
                  <input className="input" placeholder="Footer text" value={fmt.footer_text} onChange={(e) => patchFormat({ footer_text: e.target.value })} />
                  <label style={{ fontSize: 12 }}><input type="checkbox" checked={fmt.show_page_numbers} onChange={(e) => patchFormat({ show_page_numbers: e.target.checked })} /> Page numbers</label>
                </details>
                <p style={{ fontSize: 11, color: "var(--text-muted)" }}>
                  Not promised: exact Word pagination, per-word highlight colors, or a new logo upload. Page borders, fonts, margins, alignment, headers, footers, and page numbers are written into the DOCX and the HTML used for PDF.
                </p>
              </div>
            )}

            {tab === "ai" && (
              <div>
                <p style={{ fontSize: 12 }}>Section: <strong>{active?.title || "Select a section"}</strong></p>
                <textarea className="input" rows={3} placeholder="Custom instruction" value={regenNote} onChange={(e) => setRegenNote(e.target.value)} />
                {["Improve writing", "Rewrite professionally", "Make concise", "Expand content"].map((label) => (
                  <button key={label} type="button" className="btn btn-secondary btn-sm" style={{ margin: 4 }} disabled={busy || !active} onClick={() => requestRewrite(label)}>{label}</button>
                ))}
                <button type="button" className="btn btn-primary btn-sm" disabled={busy || !active} onClick={() => requestRewrite(regenNote || "Regenerate this section from verified facts")}>
                  {busy ? "Working..." : "Regenerate selected section"}
                </button>
                {proposal && (
                  <div style={{ marginTop: 12, border: "1px solid var(--border-medium)", padding: 10, borderRadius: 8 }}>
                    <strong style={{ fontSize: 13 }}>{proposal.label}</strong>
                    <p style={{ whiteSpace: "pre-wrap", fontSize: 13 }}>{proposal.content}</p>
                    <button type="button" className="btn btn-primary btn-sm" onClick={acceptProposal}>Accept</button>
                    <button type="button" className="btn btn-secondary btn-sm" onClick={() => setProposal(null)}>Reject</button>
                  </div>
                )}
              </div>
            )}

            {tab === "evidence" && (
              <div>
                {(active?.evidence_refs || []).map((ref) => (
                  <button key={ref.chunk_id || ref.filename} type="button" className="outline-item" onClick={() => setActiveRef(ref)}>
                    {ref.filename} · {ref.page_or_row || "Excerpt"}
                  </button>
                ))}
                {!active?.evidence_refs?.length && <p style={{ fontSize: 13 }}>This section has no stored source passage.</p>}
                <EvidenceDrawer activeRef={activeRef} onClose={() => setActiveRef(null)} />
              </div>
            )}

            {tab === "issues" && (
              <div>
                {issues.length === 0 && <p style={{ fontSize: 13 }}>No open issues on this draft.</p>}
                {issues.map((item, idx) => (
                  <p key={idx} style={{ fontSize: 13 }}><strong>{item.kind}.</strong> {item.text}</p>
                ))}
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setShowVersions((v) => !v)}>Versions ({report.versions?.length || 1})</button>
                {showVersions && (report.versions || []).map((v) => (
                  <div key={v.id} style={{ fontSize: 12, marginTop: 6 }}>
                    v{v.version_number} · {v.change_note}
                    <button type="button" className="btn btn-secondary btn-sm" onClick={async () => {
                      const res = await api.restoreVersion(reportId, v.version_number);
                      const model = res.report.document_model;
                      model.document_format = withFormat(model);
                      setReport(res.report);
                      setDocModel(model);
                      notify(`Restored v${v.version_number}.`);
                    }}>Restore</button>
                  </div>
                ))}
              </div>
            )}
          </aside>
        )}
      </div>
    </div>
  );
}
