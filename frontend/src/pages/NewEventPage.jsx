import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { api } from "../api/client";

const CATEGORIES = [
  { value: "workshop", label: "Workshop / Hands-on Lab" },
  { value: "seminar", label: "Seminar / Guest Lecture" },
  { value: "internship", label: "Internship Dossier" },
  { value: "project", label: "Academic / Capstone Project" },
  { value: "institutional_event", label: "Institutional Event / Cultural / Annual Day" },
];

export default function NewEventPage({ notify }) {
  const navigate = useNavigate();
  const [submitting, setSubmitting] = useState(false);
  const [form, setForm] = useState({
    title: "",
    category: "workshop",
    department: "Computer Science & Engineering",
    institution: "",
    event_date: "",
    end_date: "",
    venue: "",
    mode: "Offline",
    organizer_name: "",
    coordinator_email: "",
    target_audience: "",
    objectives: "",
    description: "",
  });

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.title.trim()) {
      notify("Event title is required.", "error");
      return;
    }
    setSubmitting(true);
    try {
      const res = await api.createEvent(form);
      notify("Event created! Now upload your source documents.");
      navigate(`/events/${res.event.id}`);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div style={{ maxWidth: 880, margin: "0 auto" }}>
      <div style={{ marginBottom: 18 }}>
        <h1 style={{ margin: 0, fontSize: 28, fontWeight: 600 }}>Create New Event Report</h1>
        <p style={{ margin: "4px 0 0", fontSize: 13.5, color: "var(--text-secondary)" }}>
          Step 1: Enter structured event details. Any unknown fields can be auto-filled later from uploaded documents.
        </p>
      </div>

      <form className="card" onSubmit={handleSubmit}>
        <h2 className="form-section">Event</h2>
        <div className="grid-2">
          <div className="form-field">
            <label>Event Title *</label>
            <input
              className="input"
              name="title"
              required
              placeholder="e.g., National Workshop on Generative AI & RAG"
              value={form.title}
              onChange={handleChange}
            />
          </div>

          <div className="form-field">
            <label>Report Category *</label>
            <select className="select" name="category" value={form.category} onChange={handleChange}>
              {CATEGORIES.map((c) => (
                <option key={c.value} value={c.value}>
                  {c.label}
                </option>
              ))}
            </select>
          </div>

          <div className="form-field">
            <label>Department</label>
            <input
              className="input"
              name="department"
              placeholder="e.g., Department of CSE"
              value={form.department}
              onChange={handleChange}
            />
          </div>

          <div className="form-field">
            <label>Institution Name</label>
            <input
              className="input"
              name="institution"
              placeholder="e.g., ABC Institute of Technology"
              value={form.institution}
              onChange={handleChange}
            />
          </div>
        </div>

        <h2 className="form-section">Schedule and place</h2>
        <div className="grid-2">
          <div className="form-field">
            <label>Start Date</label>
            <input className="input" type="date" name="event_date" value={form.event_date} onChange={handleChange} />
          </div>

          <div className="form-field">
            <label>End Date (optional)</label>
            <input className="input" type="date" name="end_date" value={form.end_date} onChange={handleChange} />
          </div>

          <div className="form-field">
            <label>Venue / Location</label>
            <input
              className="input"
              name="venue"
              placeholder="e.g., Seminar Hall B / Online Zoom"
              value={form.venue}
              onChange={handleChange}
            />
          </div>

          <div className="form-field">
            <label>Delivery Mode</label>
            <select className="select" name="mode" value={form.mode} onChange={handleChange}>
              <option value="Offline">Offline (In-Person)</option>
              <option value="Online">Online (Virtual)</option>
              <option value="Hybrid">Hybrid</option>
            </select>
          </div>
        </div>

        <h2 className="form-section">People and notes</h2>
        <div className="grid-2">
          <div className="form-field">
            <label>Coordinator / Organizer Name</label>
            <input
              className="input"
              name="organizer_name"
              placeholder="e.g., Dr. Kavita Sharma"
              value={form.organizer_name}
              onChange={handleChange}
            />
          </div>

          <div className="form-field">
            <label>Target Audience</label>
            <input
              className="input"
              name="target_audience"
              placeholder="e.g., B.Tech 3rd Year Students & Faculty"
              value={form.target_audience}
              onChange={handleChange}
            />
          </div>
        </div>

        <div className="form-field">
          <label>Event Objectives</label>
          <textarea
            className="textarea"
            rows={3}
            name="objectives"
            placeholder="Describe the primary educational or institutional objectives..."
            value={form.objectives}
            onChange={handleChange}
          />
        </div>

        <div className="form-field">
          <label>Additional Context / Notes</label>
          <textarea
            className="textarea"
            rows={2}
            name="description"
            placeholder="Optional summary or background notes..."
            value={form.description}
            onChange={handleChange}
          />
        </div>

        <div style={{ display: "flex", justifyContent: "flex-end", gap: 10 }}>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? "Creating Event..." : "Create Event & Continue to Upload"}
            <ArrowRight size={16} />
          </button>
        </div>
      </form>
    </div>
  );
}
