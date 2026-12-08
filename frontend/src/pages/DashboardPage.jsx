import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  PlusCircle,
  FolderOpen,
  FileText,
  Sparkles,
  Trash2,
  Calendar,
  MapPin,
  RefreshCw,
} from "lucide-react";
import { api } from "../api/client";

export default function DashboardPage({ notify }) {
  const [events, setEvents] = useState([]);
  const [reports, setReports] = useState([]);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  const loadData = async () => {
    setLoading(true);
    try {
      const [evRes, repRes] = await Promise.all([api.listEvents(), api.listReports()]);
      setEvents(evRes.events || []);
      setReports(repRes.reports || []);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleSeedDemo = async () => {
    try {
      const res = await api.seedDemo();
      notify("Demo workshop event seeded with sample documents.");
      await loadData();
      if (res.event_id) navigate(`/events/${res.event_id}`);
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const handleDeleteEvent = async (id, title) => {
    if (!window.confirm(`Delete event "${title}" and all its documents/reports?`)) return;
    try {
      await api.deleteEvent(id);
      notify("Event deleted.");
      loadData();
    } catch (err) {
      notify(err.message, "error");
    }
  };

  const avgReadiness = events.length
    ? Math.round(events.reduce((acc, e) => acc + (e.readiness_score || 0), 0) / events.length)
    : 0;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 12 }}>
        <div>
          <h1 style={{ margin: 0, fontSize: 28, fontWeight: 600 }}>Workspace Dashboard</h1>
          <p style={{ margin: "4px 0 0", fontSize: 13.5, color: "var(--text-secondary)" }}>
            Manage institutional events, evidence readiness, and generated reports.
          </p>
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          <button type="button" className="btn btn-secondary" onClick={handleSeedDemo}>
            <Sparkles size={15} /> Load Sample Workshop
          </button>
          <Link to="/events/new" className="btn btn-primary">
            <PlusCircle size={15} /> New Event Report
          </Link>
        </div>
      </div>

      <div className="grid-4">
        <div className="card">
          <div style={{ fontSize: 12.5, color: "var(--text-muted)" }}>Active Events</div>
          <div style={{ fontSize: 26, fontWeight: 700, marginTop: 4 }}>{events.length}</div>
        </div>
        <div className="card">
          <div style={{ fontSize: 12.5, color: "var(--text-muted)" }}>Generated Reports</div>
          <div style={{ fontSize: 26, fontWeight: 700, marginTop: 4 }}>{reports.length}</div>
        </div>
        <div className="card">
          <div style={{ fontSize: 12.5, color: "var(--text-muted)" }}>Source Files Indexed</div>
          <div style={{ fontSize: 26, fontWeight: 700, marginTop: 4 }}>
            {events.reduce((a, e) => a + (e.doc_count || 0), 0)}
          </div>
        </div>
        <div className="card">
          <div style={{ fontSize: 12.5, color: "var(--text-muted)" }}>Avg Readiness Score</div>
          <div style={{ fontSize: 26, fontWeight: 700, marginTop: 4 }}>{avgReadiness}%</div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">Your Events</h3>
          <button type="button" className="btn btn-secondary btn-sm" onClick={loadData}>
            <RefreshCw size={14} /> Refresh
          </button>
        </div>

        {loading ? (
          <p style={{ color: "var(--text-muted)", fontSize: 14 }}>Loading events...</p>
        ) : events.length === 0 ? (
          <div style={{ padding: 28, textAlign: "center", color: "var(--text-secondary)" }}>
            <p style={{ marginBottom: 12 }}>No events yet. Create one or load the seeded demo workshop.</p>
            <Link to="/events/new" className="btn btn-primary">
              Create First Event
            </Link>
          </div>
        ) : (
          <div className="grid-2">
            {events.map((ev) => (
              <div
                key={ev.id}
                style={{
                  border: "1px solid var(--border-light)",
                  borderRadius: 10,
                  padding: 16,
                  display: "flex",
                  flexDirection: "column",
                  gap: 10,
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                  <div>
                    <div style={{ display: "flex", gap: 6, marginBottom: 6, flexWrap: "wrap" }}>
                      <span className="badge badge-info">{ev.category.replace("_", " ")}</span>
                      {ev.is_demo && <span className="badge badge-neutral">Demo Seed</span>}
                      <span
                        className={`badge ${
                          ev.readiness_score >= 80
                            ? "badge-success"
                            : ev.readiness_score >= 50
                            ? "badge-warn"
                            : "badge-error"
                        }`}
                      >
                        Readiness {ev.readiness_score}%
                      </span>
                    </div>
                    <h4 style={{ margin: 0, fontSize: 15.5, fontWeight: 600 }}>{ev.title}</h4>
                  </div>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => handleDeleteEvent(ev.id, ev.title)}
                    title="Delete event"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>

                <div style={{ fontSize: 12.5, color: "var(--text-secondary)", display: "flex", gap: 14, flexWrap: "wrap" }}>
                  <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                    <Calendar size={13} /> {ev.event_date || "Date pending"}
                  </span>
                  <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                    <MapPin size={13} /> {ev.venue || "Venue pending"}
                  </span>
                </div>

                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: 4 }}>
                  <span style={{ fontSize: 12.5, color: "var(--text-muted)" }}>
                    {ev.doc_count || 0} docs · {ev.report_count || 0} reports
                  </span>
                  <Link to={`/events/${ev.id}`} className="btn btn-primary btn-sm">
                    <FolderOpen size={14} /> Open Workspace
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {reports.length > 0 && (
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Recent Reports</h3>
            <Link to="/archive" className="btn btn-secondary btn-sm">
              View All
            </Link>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Report Title</th>
                  <th>Category</th>
                  <th>Provider</th>
                  <th>Version</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {reports.slice(0, 5).map((r) => (
                  <tr key={r.id}>
                    <td style={{ fontWeight: 600 }}>{r.title}</td>
                    <td>{r.category.replace("_", " ")}</td>
                    <td>
                      <span className={`badge ${r.is_mock ? "badge-warn" : "badge-info"}`}>
                        {r.is_mock ? "Mock Output" : r.model_used}
                      </span>
                    </td>
                    <td>v{r.current_version}</td>
                    <td>
                      <Link to={`/reports/${r.id}`} className="btn btn-secondary btn-sm">
                        <FileText size={13} /> Open Editor
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
