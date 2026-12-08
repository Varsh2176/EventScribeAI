import React from "react";

export default function MiniReport({ template, quiet = false }) {
  const left = template.cover === "brief" || template.cover === "minimal" || template.cover === "technical";
  return (
    <article
      className={`mini-report cover-${template.cover}`}
      style={{ "--paper-accent": template.accent, fontFamily: template.font }}
    >
      <p className="mini-report-kicker">{template.cover === "minimal" ? "Note" : "Demonstration"}</p>
      <h3 style={{ textAlign: left ? "left" : "center" }}>{template.name}</h3>
      {template.cover === "lab" || template.cover === "conference" ? (
        <table className="mini-table">
          <tbody>
            <tr><td>Item</td><td>Record</td></tr>
            <tr><td>{template.sections[2] || "Session"}</td><td>—</td></tr>
          </tbody>
        </table>
      ) : null}
      <ol>
        {template.sections.slice(0, template.cover === "brief" || template.cover === "minimal" ? 4 : 5).map((title) => (
          <li key={title}>{title.replace(/^\d+\.\s*/, "")}</li>
        ))}
      </ol>
      {!quiet && <p className="mini-report-foot">{template.note}</p>}
    </article>
  );
}
