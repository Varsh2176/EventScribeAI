import React, { useEffect, useRef, useState } from "react";
import MiniReport from "./MiniReport";
import { STANDARD_TEMPLATES } from "./catalogPreview";

const STAGES = [
  {
    kicker: "Event details",
    title: "Record the event before any writing begins.",
    body: "Title, dates, venue, and category stay as you enter them. Empty fields are not filled in later.",
  },
  {
    kicker: "Documents",
    title: "Bring the files that the report has to follow.",
    body: "The brochure, attendance sheet, feedback file, and photographs stay attached to the event.",
  },
  {
    kicker: "Verification",
    title: "Compare a conflict before it reaches the draft.",
    body: "A date in the profile can differ from the brochure. You keep one value, or you leave it unresolved.",
  },
  {
    kicker: "Analytics",
    title: "See attendance and feedback calculated from the sheets.",
    body: "The figures below are sample labels for this demonstration. A live workspace uses the uploaded file.",
  },
  {
    kicker: "Templates",
    title: "Choose an outline that already matches the occasion.",
    body: "Fifteen standard templates, a college file you upload, or a section list you write yourself.",
  },
  {
    kicker: "Export",
    title: "Format the finished document, then export it.",
    body: "PDF, DOCX, and HTML follow the same pages. Changing the layout does not call the model again.",
  },
];

function Scene({ index }) {
  if (index === 0) {
    return (
      <div className="scene scene-form">
        <header><span>New event</span><em>Demonstration</em></header>
        <label>Event title<strong className="typed t1">Research Writing Workshop</strong></label>
        <div className="scene-split">
          <label>Start date<strong className="typed t2">12 March 2026</strong></label>
          <label>Venue<strong className="typed t3">Seminar Hall B</strong></label>
        </div>
        <label>Category<strong className="typed t4">Workshop</strong></label>
        <label>Organising department<strong className="typed t5">Computer Science</strong></label>
      </div>
    );
  }
  if (index === 1) {
    return (
      <div className="scene scene-files">
        <header><span>Event evidence</span><em>Demonstration files</em></header>
        <ul>
          <li className="file f1"><b>PDF</b><span>research-writing-brief.pdf<small>Brochure</small></span></li>
          <li className="file f2"><b>XLSX</b><span>attendance-sample.xlsx<small>Sample attendance sheet</small></span></li>
          <li className="file f3"><b>CSV</b><span>feedback-sample.csv<small>Ratings and comments</small></span></li>
          <li className="file f4"><b>JPG</b><span>session-hall.jpg<small>Photograph</small></span></li>
        </ul>
      </div>
    );
  }
  if (index === 2) {
    return (
      <div className="scene scene-verify">
        <header><span>Date conflict</span><em>Demonstration</em></header>
        <div className="compare">
          <article><small>Event profile</small><strong>12 March 2026</strong></article>
          <article><small>Brochure, page 1</small><strong>14 March 2026</strong></article>
        </div>
        <div className="resolve">
          <span>Keep profile</span>
          <span>Use brochure</span>
          <span>Leave unresolved</span>
        </div>
        <p className="verified-row"><i /> Venue “Seminar Hall B” matches the brochure.</p>
      </div>
    );
  }
  if (index === 3) {
    return (
      <div className="scene scene-analytics">
        <header><span>Sample distribution</span><em>Not a live event</em></header>
        <div className="chart-row">
          {[
            ["CSE", "46", "92%"],
            ["ECE", "31", "70%"],
            ["ME", "22", "48%"],
            ["Civil", "14", "32%"],
          ].map(([name, count, height]) => (
            <div key={name}>
              <b style={{ height }} />
              <span>{name}</span>
              <em>{count}</em>
            </div>
          ))}
        </div>
        <div className="feedback-sample">
          <span>Sample feedback · Useful</span>
          <b style={{ width: "78%" }} />
        </div>
        <ol className="timeline">
          <li><b>09:30</b> Opening</li>
          <li><b>11:00</b> Writing lab</li>
          <li><b>14:30</b> Feedback</li>
        </ol>
      </div>
    );
  }
  if (index === 4) {
    const picks = [STANDARD_TEMPLATES[0], STANDARD_TEMPLATES[1], STANDARD_TEMPLATES[11]];
    return (
      <div className="scene scene-templates">
        {picks.map((template, item) => (
          <div key={template.name} className={`pick p${item}`}>
            <MiniReport template={template} quiet />
          </div>
        ))}
      </div>
    );
  }
  return (
    <div className="scene scene-export">
      <article className="export-page">
        <small>Demonstration · page 2</small>
        <h4>4. Participation</h4>
        <p>Sample attendance is listed by department. A generated report replaces this with the uploaded sheet.</p>
      </article>
      <aside>
        <p>Format</p>
        <span>Times New Roman</span>
        <span>12 pt · justify</span>
        <span>Margin 1 in</span>
        <span>Page numbers</span>
        <div className="export-actions"><b>PDF</b><b>DOCX</b></div>
      </aside>
    </div>
  );
}

export default function ScrollStory() {
  const [active, setActive] = useState(0);
  const sentinels = useRef([]);

  useEffect(() => {
    const nodes = sentinels.current.filter(Boolean);
    if (!nodes.length) return undefined;
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) setActive(Number(entry.target.dataset.index));
        });
      },
      { rootMargin: "-42% 0px -42% 0px", threshold: 0.01 },
    );
    nodes.forEach((node) => observer.observe(node));
    return () => observer.disconnect();
  }, []);

  return (
    <section className="story" id="how-it-works">
      <div className="story-pin">
        <div className="story-copy">
          <p className="eyebrow">How it works</p>
          <h2>{STAGES[active].title}</h2>
          <p>{STAGES[active].body}</p>
          <ol>
            {STAGES.map((stage, index) => (
              <li key={stage.kicker} className={index === active ? "is-active" : ""}>
                <span>0{index + 1}</span>
                {stage.kicker}
              </li>
            ))}
          </ol>
        </div>
        <Scene key={active} index={active} />
      </div>
      <div className="story-stack">
        {STAGES.map((stage, index) => (
          <article key={stage.kicker} className="story-card">
            <p className="eyebrow">0{index + 1} · {stage.kicker}</p>
            <h2>{stage.title}</h2>
            <p>{stage.body}</p>
            <Scene index={index} />
          </article>
        ))}
      </div>
      <div className="story-track" aria-hidden="true">
        {STAGES.map((stage, index) => (
          <div
            key={stage.kicker}
            className="story-sentinel"
            data-index={index}
            ref={(node) => {
              sentinels.current[index] = node;
            }}
          />
        ))}
      </div>
    </section>
  );
}
