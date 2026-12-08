import React from "react";
import { Link } from "react-router-dom";
import Wordmark from "./Wordmark";

export default function AuthFrame({ title, lede, children }) {
  return (
    <div className="auth-split">
      <section className="auth-pane">
        <Link to="/" className="auth-home" aria-label="EventScribe AI home">
          <Wordmark />
        </Link>
        <div className="auth-copy">
          <h1>{title}</h1>
          <p>{lede}</p>
          {children}
        </div>
      </section>
      <aside className="auth-stage" aria-hidden="true">
        <p className="auth-stage-kicker">Reports that stay tied to the records you upload.</p>
        <article className="auth-report">
          <p>Demonstration</p>
          <em>Department of Computer Science</em>
          <strong>Research Writing Workshop</strong>
          <span>12 March 2026 · Seminar Hall B</span>
          <ul>
            <li>1. Event overview</li>
            <li>4. Participation</li>
            <li>6. Feedback</li>
          </ul>
          <footer>Page 1 · evidence [1]</footer>
        </article>
        <ul className="auth-notes">
          <li>Verified fields stay attached to a source.</li>
          <li>Attendance and feedback are calculated, then written.</li>
        </ul>
      </aside>
    </div>
  );
}
