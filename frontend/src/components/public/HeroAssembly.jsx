import React from "react";

export default function HeroAssembly() {
  return (
    <div className="hero-stage" aria-hidden="true">
      <article className="source-doc source-brochure">
        <p>Brochure</p>
        <strong>Research Writing Workshop</strong>
        <em>12 March 2026</em>
        <em>Seminar Hall B</em>
      </article>
      <article className="source-doc source-sheet">
        <p>Attendance · sample</p>
        <table>
          <thead><tr><th>Name</th><th>Dept</th><th>In</th></tr></thead>
          <tbody>
            <tr><td>A. Rao</td><td>CSE</td><td>Yes</td></tr>
            <tr><td>M. Iyer</td><td>ECE</td><td>Yes</td></tr>
            <tr><td>S. Khan</td><td>ME</td><td>No</td></tr>
          </tbody>
        </table>
      </article>
      <article className="source-doc source-feedback">
        <p>Feedback · sample</p>
        <div className="demo-meter"><span>Useful</span><b style={{ width: "78%" }} /></div>
        <div className="demo-meter"><span>Pace</span><b style={{ width: "54%" }} /></div>
        <small>Demonstration chart</small>
      </article>
      <article className="hero-report">
        <p className="demo-stamp">Demonstration</p>
        <p className="report-inst">Department of Computer Science</p>
        <h3>Hands-on Workshop on Research Writing</h3>
        <p className="report-meta">12 March 2026 · Seminar Hall B</p>
        <p className="report-prose">
          The uploaded brief describes a one-day workshop for undergraduate students. This sentence is sample text, not a live event. <sup>[1]</sup>
        </p>
        <table>
          <thead><tr><th>Dept</th><th>Present</th></tr></thead>
          <tbody>
            <tr><td>CSE</td><td>46</td></tr>
            <tr><td>ECE</td><td>31</td></tr>
          </tbody>
        </table>
        <div className="report-bars" aria-hidden="true">
          <i style={{ height: "70%" }} /><i style={{ height: "48%" }} /><i style={{ height: "36%" }} />
        </div>
        <footer><span>Evidence [1] brochure</span><span>1</span></footer>
      </article>
    </div>
  );
}
