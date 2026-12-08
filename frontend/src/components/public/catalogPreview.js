/** Public previews of the 15 built-in templates. Sample sentences are not event evidence. */

function demoBody(templateName, sectionTitle) {
  return `Demonstration text for the “${sectionTitle}” section of ${templateName}. A generated report replaces this with verified facts from the selected event.`;
}

function template(name, font, accent, cover, sections, note) {
  return {
    name,
    font,
    accent,
    cover,
    note,
    sections,
    pages: [
      { kind: "cover", title: `Demonstration — ${name}` },
      ...chunk(sections, 2).map((group) => ({
        kind: "body",
        blocks: group.map((title) => ({ title, body: demoBody(name, title) })),
      })),
    ],
  };
}

function chunk(items, size) {
  const pages = [];
  for (let i = 0; i < items.length; i += size) pages.push(items.slice(i, i + size));
  return pages;
}

export const STANDARD_TEMPLATES = [
  template(
    "Institutional Academic Standard",
    '"Times New Roman", Times, serif',
    "#1E3A5F",
    "formal",
    ["1. Event Overview", "2. Objectives", "3. Session Schedule", "4. Participation", "5. Activities and Proceedings", "6. Feedback Analysis", "7. Outcomes", "8. Conclusion"],
    "Formal cover, schedule, participation, feedback, and signatures.",
  ),
  template(
    "Technical Workshop Report",
    "Calibri, Carlito, sans-serif",
    "#0F4C5C",
    "technical",
    ["1. Workshop Brief", "2. Technical Modules", "3. Resource Persons", "4. Lab Checklist", "5. Attendance and Cohort", "6. Technical Feedback", "7. Technical Close"],
    "Left-aligned engineering outline with a lab checklist.",
  ),
  template(
    "Hands-on Lab Report",
    "Cambria, Georgia, serif",
    "#1B4332",
    "lab",
    ["1. Experiment Aim", "2. Apparatus and Setup", "3. Procedure", "4. Observations", "5. Results", "6. Safety and Close"],
    "Procedure, observations, and a page border.",
  ),
  template(
    "Seminar Report",
    "Georgia, 'Times New Roman', serif",
    "#1E3A5F",
    "seminar",
    ["1. Seminar Theme", "2. Speaker", "3. Discussion", "4. Audience", "5. Recommendations"],
    "Theme, speaker, discussion, and recommendations. No photograph section.",
  ),
  template(
    "Conference Report",
    "Arial, Helvetica, sans-serif",
    "#1E3A5F",
    "conference",
    ["1. Conference Scope", "2. Organising Committee", "3. Tracks and Papers", "4. Session Schedule", "5. Delegates", "6. Resolutions"],
    "Committee, session table, and delegate participation.",
  ),
  template(
    "Faculty Development Program Report",
    '"Times New Roman", Times, serif',
    "#3D405B",
    "formal",
    ["1. Programme Need", "2. Resource Persons", "3. Session Plan", "4. Faculty Participation", "5. Faculty Feedback", "6. Action Plan"],
    "Wider line spacing, session plan, and an action plan.",
  ),
  template(
    "Internship Report",
    '"Times New Roman", Times, serif',
    "#1E3A5F",
    "brief",
    ["1. Assignment", "2. Problem Statement", "3. Work Log", "4. Skills Applied", "5. Evaluation"],
    "Host, problem, work log, and evaluation. No photographs.",
  ),
  template(
    "Industrial Visit Report",
    "Calibri, Carlito, sans-serif",
    "#1E3A5F",
    "visit",
    ["1. Visit Particulars", "2. Industry Profile", "3. Itinerary", "4. Observations", "5. Learning Outcomes"],
    "Itinerary table and a photograph section at the end.",
  ),
  template(
    "Guest Lecture Report",
    "Georgia, 'Times New Roman', serif",
    "#1E3A5F",
    "seminar",
    ["1. Lecture Theme", "2. Speaker Profile", "3. Session Notes", "4. Student Response"],
    "Short lecture record without a photograph block.",
  ),
  template(
    "Student Project Report",
    "Cambria, Georgia, serif",
    "#1E3A5F",
    "brief",
    ["1. Abstract", "2. Problem", "3. Method", "4. Results Table", "5. Conclusion"],
    "Abstract, method, and a results table. No feedback chart.",
  ),
  template(
    "Hackathon Report",
    "Arial, Helvetica, sans-serif",
    "#9B2226",
    "technical",
    ["1. Challenge", "2. Teams", "3. Timeline", "4. Judging", "5. Results", "6. Event Photographs"],
    "Left-aligned timeline, judging, and photographs.",
  ),
  template(
    "Executive Impact Summary",
    "Arial, Helvetica, sans-serif",
    "#1E3A5F",
    "brief",
    ["Purpose", "Reach", "Response", "Decision"],
    "Four sections. No photographs or page border.",
  ),
  template(
    "Accreditation Evidence Report",
    '"Times New Roman", Times, serif',
    "#1E3A5F",
    "formal",
    ["1. Activity Identification", "2. Mapped Criteria", "3. Evidence Index", "4. Participation Evidence", "5. Stakeholder Feedback", "6. Compliance Notes"],
    "Mapped criteria and an evidence index. Header reads “Accreditation evidence file”.",
  ),
  template(
    "Detailed Institutional Report",
    '"Times New Roman", Times, serif',
    "#1E3A5F",
    "formal",
    ["1. Introduction", "2. Committee", "3. Budget Note", "4. Programme Schedule", "5. Participation", "6. Proceedings", "7. Feedback", "8. Photographs", "9. Annexures"],
    "Long file with budget, photographs, and an annexure list.",
  ),
  template(
    "Minimal Professional Report",
    "Georgia, 'Times New Roman', serif",
    "#334155",
    "minimal",
    ["Summary", "What took place", "Result", "Note"],
    "Four left-aligned sections. No tables, charts, border, or photographs.",
  ),
];

export const DEMO_NOTICE = "Demonstration preview only. These sentences are not facts about any event.";
