import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { FileText, Download, Trash2, Search } from "lucide-react";
import { api } from "../api/client";

export default function ArchivePage({ notify }) {
  const [reports, setReports] = useState([]);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.listReports();
      setReports(res.reports || []);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleDelete = async (id, title) => {
    if (!window.confirm(`Delete report "${title}"?`)) return;
    try {
      await api.deleteReport(id);
      notify("Report deleted.");
      load();
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const filtered = reports.filter((r) => {
    const matchesCat = category === "all" || r.category === category;
    const matchesQ =
      !query.trim() ||
      r.title.toLowerCase().includes(query.toLowerCase()) ||
      (r.event_title || "").toLowerCase().includes(query.toLowerCase());
    return matchesCat && matchesQ;
  });

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div>
        <h1 style={{ margin: 0, fontSize: 28, fontWeight: 600 }}>Report History &amp; Archive</h1>
        <p style={{ margin: "4px 0 0", fontSize: 13.5, color: "var(--text-secondary)" }}>
          Browse, edit, and export saved drafts and finalized institutional reports.
        </p>
      </div>

      <div className="card" style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "center" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, flex: 1, minWidth: 220 }}>
          <Search size={16} color="var(--text-muted)" />
          <input
            className="input"
            placeholder="Search by report or event title..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <select className="select" style={{ width: 200 }} value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="all">All Categories</option>
          <option value="workshop">Workshop</option>
          <option value="seminar">Seminar</option>
          <option value="internship">Internship</option>
          <option value="project">Project</option>
          <option value="institutional_event">Institutional Event</option>
        </select>
      </div>

      <div className="card">
        {loading ? (
          <p>Loading archive...</p>
        ) : filtered.length === 0 ? (
          <div style={{ textAlign: "center", padding: 28, color: "var(--text-secondary)" }}>
            No matching reports found. Generate a report from any event workspace.
          </div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Report</th>
                  <th>Category</th>
                  <th>Provider</th>
                  <th>Status</th>
                  <th>Version</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((r) => (
                  <tr key={r.id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{r.title}</div>
                      <div style={{ fontSize: 12, color: "var(--text-muted)" }}>{r.event_title}</div>
                    </td>
                    <td>{r.category.replace("_", " ")}</td>
                    <td>
                      <span className={`badge ${r.is_mock ? "badge-warn" : "badge-info"}`}>
                        {r.is_mock ? "Mock" : r.model_used}
                      </span>
                    </td>
                    <td><span className="badge badge-neutral">{r.status}</span></td>
                    <td>v{r.current_version}</td>
                    <td>
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                        <Link to={`/reports/${r.id}`} className="btn btn-primary btn-sm">
                          <FileText size={13} /> Edit
                        </Link>
                        <a href={api.docxUrl(r.id)} className="btn btn-secondary btn-sm" download>
                          <Download size={13} /> DOCX
                        </a>
                        <a href={api.pdfUrl(r.id)} className="btn btn-secondary btn-sm" download>
                          <Download size={13} /> PDF
                        </a>
                        <button
                          type="button"
                          className="btn btn-danger btn-sm"
                          onClick={() => handleDelete(r.id, r.title)}
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
