import React, { useEffect, useMemo, useState } from "react";
import { Check, Layers, Star } from "lucide-react";
import { api } from "../api/client";

const EVENT_CATEGORIES = [
  { value: "", label: "All categories" },
  { value: "workshop", label: "Workshop" },
  { value: "seminar", label: "Seminar" },
  { value: "internship", label: "Internship" },
  { value: "project", label: "Project" },
  { value: "institutional_event", label: "Institutional event" },
];

const TYPE_LABELS = {
  academic: "Academic",
  workshop: "Workshop",
  lab: "Lab",
  seminar: "Seminar",
  conference: "Conference",
  fdp: "Faculty development",
  internship: "Internship",
  visit: "Industrial visit",
  lecture: "Guest lecture",
  project: "Student project",
  hackathon: "Hackathon",
  executive: "Executive",
  accreditation: "Accreditation",
  detailed: "Detailed",
  minimal: "Minimal",
  college: "College",
  custom: "Custom",
};

const FONTS = ["Times New Roman", "Georgia", "Calibri", "Cambria", "Arial", "Helvetica"];

const EMPTY_CUSTOM = {
  name: "",
  description: "",
  categories: ["workshop"],
  writing_style: "academic",
  default_length: "standard",
  sections: [
    { id: "overview", title: "Overview", query: "overview", extras: "none" },
    { id: "outcomes", title: "Outcomes", query: "outcomes", extras: "none" },
  ],
  layout: {
    font_family: "Times New Roman",
    font_size_pt: 12,
    body_align: "justify",
    line_spacing: 1.15,
    margin_top_in: 1,
    margin_bottom_in: 1,
    margin_left_in: 1,
    margin_right_in: 1,
    border: "none",
    show_page_numbers: true,
    header_text: "",
    footer_text: "",
    photo_placement: "end",
    include_signatures: true,
    institution_name: "",
    header_department: "",
  },
};

function pagesOf(sections) {
  const pages = [];
  for (let i = 0; i < sections.length; i += 2) pages.push(sections.slice(i, i + 2));
  return pages.length ? pages : [[]];
}

export default function TemplateStudioPage({ notify }) {
  const [mode, setMode] = useState("standard");
  const [templates, setTemplates] = useState([]);
  const [events, setEvents] = useState([]);
  const [selectedEventId, setSelectedEventId] = useState("");
  const [activeId, setActiveId] = useState("");
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [favoritesOnly, setFavoritesOnly] = useState(false);
  const [compareLeft, setCompareLeft] = useState("");
  const [compareRight, setCompareRight] = useState("");
  const [pageIndex, setPageIndex] = useState(0);
  const [draft, setDraft] = useState(null);
  const [applyMode, setApplyMode] = useState("both");
  const [collegeName, setCollegeName] = useState("");
  const [custom, setCustom] = useState(EMPTY_CUSTOM);
  const [editingId, setEditingId] = useState("");

  const reload = async () => {
    const [tplRes, evRes] = await Promise.all([api.listTemplates(), api.listEvents()]);
    const list = tplRes.templates || [];
    setTemplates(list);
    setEvents(evRes.events || []);
    if (!selectedEventId && evRes.events?.length) setSelectedEventId(evRes.events[0].id);
    if (!activeId && list.length) setActiveId(list[0].id);
    return list;
  };

  useEffect(() => {
    reload().catch((err) => notify(err.message, "error"));
  }, []);

  const active = templates.find((tpl) => tpl.id === activeId) || null;
  const standard = templates.filter((tpl) => tpl.is_builtin);
  const owned = templates.filter((tpl) => !tpl.is_builtin);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return standard.filter((tpl) => {
      if (favoritesOnly && !tpl.is_favorite) return false;
      if (category && !(tpl.categories || []).includes(category)) return false;
      if (typeFilter && tpl.template_type !== typeFilter) return false;
      if (!q) return true;
      return `${tpl.name} ${tpl.description}`.toLowerCase().includes(q);
    });
  }, [standard, query, category, typeFilter, favoritesOnly]);

  const sampleSections = active?.sample?.sections || [];
  const previewPages = pagesOf(sampleSections);
  const safePage = Math.min(pageIndex, previewPages.length - 1);

  const choose = async (tpl) => {
    setActiveId(tpl.id);
    setPageIndex(0);
    if (!selectedEventId) return;
    try {
      await api.selectTemplate(selectedEventId, tpl.id);
      notify(`“${tpl.name}” will be used the next time this event generates a report.`);
      const list = await reload();
      setActiveId(tpl.id);
      if (!list.find((item) => item.id === tpl.id)) setActiveId(list[0]?.id || "");
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const toggleFavorite = async (tpl) => {
    try {
      if (tpl.is_favorite) await api.unfavoriteTemplate(tpl.id);
      else await api.favoriteTemplate(tpl.id);
      await reload();
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const onExtract = async (file) => {
    if (!file) return;
    try {
      const res = await api.extractTemplate(file);
      setDraft(res.draft);
      setCollegeName(file.name.replace(/\.[^.]+$/, ""));
      notify("Structure extracted. Body text from the file was not saved.");
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const saveCollege = async () => {
    if (!draft) return;
    const fromFile = (draft.headings || []).map((heading, index) => ({
      id: `section-${index + 1}`,
      title: heading.title,
      query: heading.title,
      extras: "none",
    }));
    const fallback = [
      { id: "overview", title: "Overview", query: "overview", extras: "none" },
      { id: "activities", title: "Proceedings", query: "proceedings", extras: "none" },
      { id: "outcomes", title: "Outcomes", query: "outcomes", extras: "none" },
    ];
    const sections = applyMode === "formatting" ? fallback : fromFile;
    if (!sections.length) {
      notify("Add at least one heading before saving.", "error");
      return;
    }
    try {
      await api.saveTemplate({
        name: collegeName || "College template",
        description: `Saved from ${draft.filename}. ${draft.ignored_prose_note || ""}`.trim(),
        categories: ["workshop", "seminar", "institutional_event"],
        writing_style: "academic",
        default_length: "standard",
        sections,
        layout: applyMode === "structure" ? { template_type: "college" } : { ...(draft.layout || {}), template_type: "college" },
        template_type: "college",
        source_kind: "college",
      });
      setDraft(null);
      notify("College template saved. It is not part of any event’s evidence.");
      setMode("standard");
      await reload();
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const editOwned = (tpl) => {
    setEditingId(tpl.id);
    setCustom({
      name: tpl.name,
      description: tpl.description || "",
      categories: tpl.categories?.length ? tpl.categories : ["workshop"],
      writing_style: tpl.writing_style || "academic",
      default_length: tpl.default_length || "standard",
      sections: (tpl.sections || []).map((section) => ({ ...section })),
      layout: { ...EMPTY_CUSTOM.layout, ...(tpl.layout || {}) },
    });
    setMode("custom");
  };

  const saveCustom = async () => {
    const payload = {
      ...custom,
      source_kind: "custom",
      template_type: "custom",
      layout: { ...custom.layout, template_type: "custom" },
    };
    try {
      if (editingId) await api.updateTemplate(editingId, payload);
      else await api.saveTemplate(payload);
      notify(editingId ? "Custom template updated." : "Custom template saved.");
      setEditingId("");
      setCustom(EMPTY_CUSTOM);
      await reload();
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const left = templates.find((tpl) => tpl.id === compareLeft);
  const right = templates.find((tpl) => tpl.id === compareRight);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div>
        <h1 style={{ margin: 0, fontSize: 28, fontWeight: 600 }}>Smart Template Studio</h1>
        <p style={{ margin: "4px 0 0", fontSize: 13.5, color: "var(--text-secondary)" }}>
          Choose a standard outline, upload a college template, or build your own. Formatting does not call the model, and uploaded files are not added to event evidence.
        </p>
      </div>

      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        {[
          ["standard", "Standard templates"],
          ["college", "College template"],
          ["custom", "Custom template"],
        ].map(([id, label]) => (
          <button key={id} type="button" className={`btn ${mode === id ? "btn-primary" : "btn-secondary"}`} onClick={() => setMode(id)}>
            {label}
          </button>
        ))}
      </div>

      {mode === "standard" && (
        <>
          <div className="card" style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end" }}>
            <div className="form-field" style={{ minWidth: 180, flex: 1, marginBottom: 0 }}>
              <label>Search</label>
              <input className="input" value={query} placeholder="Search templates" onChange={(e) => setQuery(e.target.value)} />
            </div>
            <div className="form-field" style={{ minWidth: 160, marginBottom: 0 }}>
              <label>Event category</label>
              <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
                {EVENT_CATEGORIES.map((item) => (
                  <option key={item.value || "all"} value={item.value}>{item.label}</option>
                ))}
              </select>
            </div>
            <div className="form-field" style={{ minWidth: 160, marginBottom: 0 }}>
              <label>Template type</label>
              <select className="select" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
                <option value="">All types</option>
                {Object.entries(TYPE_LABELS).filter(([key]) => !["college", "custom"].includes(key)).map(([key, label]) => (
                  <option key={key} value={key}>{label}</option>
                ))}
              </select>
            </div>
            <label style={{ display: "flex", gap: 6, alignItems: "center", fontSize: 13 }}>
              <input type="checkbox" checked={favoritesOnly} onChange={(e) => setFavoritesOnly(e.target.checked)} />
              Favorites
            </label>
            {events.length > 0 && (
              <div className="form-field" style={{ minWidth: 220, marginBottom: 0 }}>
                <label>Use with event</label>
                <select className="select" value={selectedEventId} onChange={(e) => setSelectedEventId(e.target.value)}>
                  {events.map((event) => (
                    <option key={event.id} value={event.id}>{event.title}</option>
                  ))}
                </select>
              </div>
            )}
          </div>

          <div className="grid-2 studio-split">
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {filtered.map((tpl) => (
                <div
                  key={tpl.id}
                  className="card"
                  onClick={() => {
                    setActiveId(tpl.id);
                    setPageIndex(0);
                  }}
                  style={{ cursor: "pointer", border: activeId === tpl.id ? "2px solid var(--brand-primary)" : "1px solid var(--border-light)" }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "center" }}>
                    <strong style={{ display: "flex", gap: 8, alignItems: "center" }}>
                      <Layers size={16} color="var(--brand-primary)" /> {tpl.name}
                    </strong>
                    <span className="badge badge-info">{TYPE_LABELS[tpl.template_type] || tpl.template_type}</span>
                  </div>
                  <p style={{ margin: "8px 0", fontSize: 13, color: "var(--text-secondary)" }}>{tpl.description}</p>
                  <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 8 }}>
                    {(tpl.categories || []).map((item) => (
                      <span key={item} className="badge badge-neutral">{item.replace(/_/g, " ")}</span>
                    ))}
                    {tpl.is_favorite && <span className="badge badge-success">Favorite</span>}
                  </div>
                  <div style={{ display: "flex", gap: 8 }}>
                    <button type="button" className="btn btn-secondary btn-sm" onClick={(e) => { e.stopPropagation(); toggleFavorite(tpl); }}>
                      <Star size={14} /> {tpl.is_favorite ? "Unfavorite" : "Favorite"}
                    </button>
                    <button type="button" className="btn btn-primary btn-sm" onClick={(e) => { e.stopPropagation(); choose(tpl); }}>
                      <Check size={14} /> Use for this event
                    </button>
                  </div>
                </div>
              ))}
              {filtered.length === 0 && <div className="card">No standard template matches these filters.</div>}
            </div>

            <div className="card" style={{ background: "#fff" }}>
              {active ? (
                <>
                  <div style={{ background: "#fff7ed", border: "1px solid #fdba74", borderRadius: 8, padding: 10, fontSize: 12.5, marginBottom: 12 }}>
                    {active.sample?.notice || "Demonstration preview only. These sentences are not facts about any event."}
                  </div>
                  <div style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 6 }}>
                    Page {safePage + 1} of {previewPages.length + 1} · {active.layout?.font_family || "Times New Roman"} · {active.layout?.font_size_pt || 12} pt
                  </div>
                  {safePage === 0 ? (
                    <div style={{ minHeight: 220, border: active.layout?.border === "page" ? "1px solid var(--brand-primary)" : "1px solid var(--border-light)", padding: 16 }}>
                      <div style={{ textAlign: "center" }}>
                        <div style={{ fontSize: 12, letterSpacing: 0.4 }}>{active.layout?.header_text || "Demonstration cover"}</div>
                        <h2 style={{ margin: "18px 0 8px" }}>{active.sample?.title || active.name}</h2>
                        <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>{active.description}</p>
                      </div>
                    </div>
                  ) : (
                    <div style={{ minHeight: 220, border: "1px solid var(--border-light)", padding: 16, textAlign: active.layout?.body_align || "left" }}>
                      {(previewPages[safePage - 1] || []).map((section) => (
                        <div key={section.title} style={{ marginBottom: 14 }}>
                          <h3 style={{ margin: "0 0 6px", fontSize: 16 }}>{section.title}</h3>
                          <p style={{ margin: 0, fontSize: 13.5 }}>{section.body}</p>
                        </div>
                      ))}
                    </div>
                  )}
                  <div style={{ display: "flex", justifyContent: "space-between", marginTop: 12 }}>
                    <button type="button" className="btn btn-secondary btn-sm" disabled={safePage === 0} onClick={() => setPageIndex(safePage - 1)}>Previous page</button>
                    <button type="button" className="btn btn-secondary btn-sm" disabled={safePage >= previewPages.length} onClick={() => setPageIndex(safePage + 1)}>Next page</button>
                  </div>
                </>
              ) : (
                <p>Select a template to see its demonstration pages.</p>
              )}
            </div>
          </div>

          <div className="card">
            <h3 className="card-title">Compare two templates</h3>
            <div className="grid-2">
              <select className="select" value={compareLeft} onChange={(e) => setCompareLeft(e.target.value)}>
                <option value="">First template</option>
                {standard.map((tpl) => <option key={tpl.id} value={tpl.id}>{tpl.name}</option>)}
              </select>
              <select className="select" value={compareRight} onChange={(e) => setCompareRight(e.target.value)}>
                <option value="">Second template</option>
                {standard.map((tpl) => <option key={tpl.id} value={tpl.id}>{tpl.name}</option>)}
              </select>
            </div>
            {left && right && (
              <div className="grid-2" style={{ marginTop: 12 }}>
                {[left, right].map((tpl) => (
                  <div key={tpl.id}>
                    <strong>{tpl.name}</strong>
                    <div style={{ fontSize: 12.5, color: "var(--text-secondary)", margin: "4px 0 8px" }}>
                      {(tpl.layout?.font_family || "Times New Roman")} · {tpl.sections?.length || 0} sections · photos {tpl.layout?.photo_placement || "end"}
                    </div>
                    <ol style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
                      {(tpl.sections || []).map((section) => <li key={section.id}>{section.title}</li>)}
                    </ol>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}

      {mode === "college" && (
        <div className="grid-2">
          <div className="card">
            <h3 className="card-title">Upload a college template</h3>
            <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>
              DOCX keeps editable formatting. PDF and HTML recover headings, and PDF does not reproduce fonts or margins. TXT is structure only. The file’s dates, speakers, and counts are discarded.
            </p>
            <input
              className="input"
              type="file"
              accept=".docx,.pdf,.html,.htm,.txt"
              onChange={(e) => onExtract(e.target.files?.[0])}
            />
            {draft && (
              <>
                <div style={{ background: "#fff7ed", border: "1px solid #fdba74", borderRadius: 8, padding: 10, fontSize: 12.5, margin: "12px 0" }}>
                  {draft.ignored_prose_note}
                  {(draft.unsupported || []).length > 0 && <div style={{ marginTop: 6 }}>{draft.unsupported.join(" ")}</div>}
                </div>
                <div className="form-field">
                  <label>Template name</label>
                  <input className="input" value={collegeName} onChange={(e) => setCollegeName(e.target.value)} />
                </div>
                <div className="form-field">
                  <label>What to keep</label>
                  <select className="select" value={applyMode} onChange={(e) => setApplyMode(e.target.value)}>
                    <option value="structure">Structure only</option>
                    <option value="formatting">Formatting only</option>
                    <option value="both">Structure and formatting</option>
                  </select>
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                  {(draft.headings || []).map((heading, index) => (
                    <input
                      key={`${heading.title}-${index}`}
                      className="input"
                      value={heading.title}
                      onChange={(e) => {
                        const headings = draft.headings.map((item, itemIndex) => itemIndex === index ? { ...item, title: e.target.value } : item);
                        setDraft({ ...draft, headings });
                      }}
                    />
                  ))}
                </div>
                <button type="button" className="btn btn-secondary" style={{ marginTop: 8 }} onClick={() => setDraft({ ...draft, headings: [...(draft.headings || []), { title: "New section", level: 1 }] })}>
                  Add heading
                </button>
                <button type="button" className="btn btn-primary" style={{ marginTop: 8 }} onClick={saveCollege}>
                  Save as college template
                </button>
              </>
            )}
          </div>
          <div className="card">
            <h3 className="card-title">Saved college templates</h3>
            {owned.filter((tpl) => tpl.source_kind === "college").map((tpl) => (
              <div key={tpl.id} style={{ padding: "8px 0", borderBottom: "1px solid var(--border-light)" }}>
                <strong>{tpl.name}</strong>
                <div style={{ fontSize: 12.5, color: "var(--text-secondary)" }}>{tpl.sections?.length || 0} sections</div>
              </div>
            ))}
            {owned.filter((tpl) => tpl.source_kind === "college").length === 0 && <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>No college template saved yet.</p>}
          </div>
        </div>
      )}

      {mode === "custom" && (
        <div className="grid-2">
          <div className="card">
            <h3 className="card-title">{editingId ? "Edit custom template" : "Create custom template"}</h3>
            <div className="form-field">
              <label>Name</label>
              <input className="input" value={custom.name} onChange={(e) => setCustom({ ...custom, name: e.target.value })} />
            </div>
            <div className="form-field">
              <label>Description</label>
              <input className="input" value={custom.description} onChange={(e) => setCustom({ ...custom, description: e.target.value })} />
            </div>
            <div className="grid-2">
              <div className="form-field">
                <label>Category</label>
                <select className="select" value={custom.categories[0]} onChange={(e) => setCustom({ ...custom, categories: [e.target.value] })}>
                  {EVENT_CATEGORIES.filter((item) => item.value).map((item) => <option key={item.value} value={item.value}>{item.label}</option>)}
                </select>
              </div>
              <div className="form-field">
                <label>Institution on cover</label>
                <input className="input" value={custom.layout.institution_name || ""} onChange={(e) => setCustom({ ...custom, layout: { ...custom.layout, institution_name: e.target.value } })} />
              </div>
            </div>
            <div className="form-field">
              <label>Department</label>
              <input className="input" value={custom.layout.header_department || ""} onChange={(e) => setCustom({ ...custom, layout: { ...custom.layout, header_department: e.target.value } })} />
            </div>
            <strong style={{ fontSize: 13 }}>Sections</strong>
            {custom.sections.map((section, index) => (
              <div key={`${section.id}-${index}`} style={{ display: "grid", gridTemplateColumns: "1fr 150px auto auto", gap: 6, marginTop: 6 }}>
                <input className="input" value={section.title} onChange={(e) => {
                  const sections = custom.sections.map((item, itemIndex) => itemIndex === index ? { ...item, title: e.target.value, query: e.target.value } : item);
                  setCustom({ ...custom, sections });
                }} />
                <select className="select" value={section.extras || "none"} onChange={(e) => {
                  const sections = custom.sections.map((item, itemIndex) => itemIndex === index ? { ...item, extras: e.target.value } : item);
                  setCustom({ ...custom, sections });
                }}>
                  <option value="none">Text only</option>
                  <option value="schedule">Schedule table</option>
                  <option value="attendance">Attendance table</option>
                  <option value="feedback">Feedback table</option>
                  <option value="photos">Photographs</option>
                </select>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={index === 0}
                  onClick={() => {
                    const sections = [...custom.sections];
                    [sections[index - 1], sections[index]] = [sections[index], sections[index - 1]];
                    setCustom({ ...custom, sections });
                  }}
                >
                  Up
                </button>
                <button type="button" className="btn btn-secondary btn-sm" onClick={() => setCustom({ ...custom, sections: custom.sections.filter((_, itemIndex) => itemIndex !== index) })}>Remove</button>
              </div>
            ))}
            <button type="button" className="btn btn-secondary btn-sm" style={{ marginTop: 8 }} onClick={() => setCustom({ ...custom, sections: [...custom.sections, { id: `section-${custom.sections.length + 1}`, title: "New section", query: "section", extras: "none" }] })}>
              Add section
            </button>
            <div className="grid-2" style={{ marginTop: 12 }}>
              <div className="form-field">
                <label>Font</label>
                <select className="select" value={custom.layout.font_family} onChange={(e) => setCustom({ ...custom, layout: { ...custom.layout, font_family: e.target.value } })}>
                  {FONTS.map((font) => <option key={font}>{font}</option>)}
                </select>
              </div>
              <div className="form-field">
                <label>Size (pt)</label>
                <input className="input" type="number" min="10" max="16" value={custom.layout.font_size_pt} onChange={(e) => setCustom({ ...custom, layout: { ...custom.layout, font_size_pt: Number(e.target.value) } })} />
              </div>
              <div className="form-field">
                <label>Alignment</label>
                <select className="select" value={custom.layout.body_align} onChange={(e) => setCustom({ ...custom, layout: { ...custom.layout, body_align: e.target.value } })}>
                  <option value="justify">Justified</option>
                  <option value="left">Left</option>
                </select>
              </div>
              <div className="form-field">
                <label>Line spacing</label>
                <input className="input" type="number" step="0.05" min="1" max="2" value={custom.layout.line_spacing} onChange={(e) => setCustom({ ...custom, layout: { ...custom.layout, line_spacing: Number(e.target.value) } })} />
              </div>
              <div className="form-field">
                <label>Margins (inches)</label>
                <input className="input" type="number" step="0.05" min="0.5" max="1.5" value={custom.layout.margin_top_in} onChange={(e) => {
                  const margin = Number(e.target.value);
                  setCustom({ ...custom, layout: { ...custom.layout, margin_top_in: margin, margin_bottom_in: margin, margin_left_in: margin, margin_right_in: margin } });
                }} />
              </div>
              <div className="form-field">
                <label>Page border</label>
                <select className="select" value={custom.layout.border} onChange={(e) => setCustom({ ...custom, layout: { ...custom.layout, border: e.target.value } })}>
                  <option value="none">None</option>
                  <option value="page">Page border</option>
                </select>
              </div>
            </div>
            <div className="form-field">
              <label>Header</label>
              <input className="input" value={custom.layout.header_text || ""} onChange={(e) => setCustom({ ...custom, layout: { ...custom.layout, header_text: e.target.value } })} />
            </div>
            <div className="form-field">
              <label>Footer</label>
              <input className="input" value={custom.layout.footer_text || ""} onChange={(e) => setCustom({ ...custom, layout: { ...custom.layout, footer_text: e.target.value } })} />
            </div>
            <label style={{ display: "flex", gap: 6, fontSize: 13, marginBottom: 8 }}>
              <input type="checkbox" checked={custom.layout.show_page_numbers !== false} onChange={(e) => setCustom({ ...custom, layout: { ...custom.layout, show_page_numbers: e.target.checked } })} />
              Page numbers
            </label>
            <label style={{ display: "flex", gap: 6, fontSize: 13, marginBottom: 8 }}>
              <input type="checkbox" checked={custom.layout.include_signatures !== false} onChange={(e) => setCustom({ ...custom, layout: { ...custom.layout, include_signatures: e.target.checked } })} />
              Signature blocks
            </label>
            <div className="form-field">
              <label>Photograph placement</label>
              <select className="select" value={custom.layout.photo_placement || "end"} onChange={(e) => setCustom({ ...custom, layout: { ...custom.layout, photo_placement: e.target.value } })}>
                <option value="end">End of report</option>
                <option value="inline">With the photograph section</option>
                <option value="none">No photographs</option>
              </select>
            </div>
            <button type="button" className="btn btn-primary" onClick={saveCustom}>Save template</button>
          </div>
          <div className="card">
            <h3 className="card-title">Your templates</h3>
            {owned.map((tpl) => (
              <div key={tpl.id} style={{ padding: "8px 0", borderBottom: "1px solid var(--border-light)" }}>
                <strong>{tpl.name}</strong>
                <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginBottom: 6 }}>{tpl.source_kind} · {tpl.sections?.length || 0} sections</div>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={() => editOwned(tpl)}>Edit</button>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={async () => { await api.duplicateTemplate(tpl.id); await reload(); }}>Duplicate</button>
                  <button type="button" className="btn btn-secondary btn-sm" onClick={async () => { await api.deleteTemplate(tpl.id); await reload(); }}>Delete</button>
                </div>
              </div>
            ))}
            {owned.length === 0 && <p style={{ fontSize: 13, color: "var(--text-secondary)" }}>Custom and college templates you save appear here.</p>}
          </div>
        </div>
      )}
    </div>
  );
}
