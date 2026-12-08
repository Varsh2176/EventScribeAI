import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { BarChart3, FileOutput, ScanSearch, ShieldCheck, Upload } from "lucide-react";
import Wordmark from "../components/public/Wordmark";
import MiniReport from "../components/public/MiniReport";
import { STANDARD_TEMPLATES } from "../components/public/catalogPreview";

const NAV = [
  ["Features", "#features"],
  ["How It Works", "#workflow"],
  ["Templates", "#templates"],
];

const OCCASIONS = [
  ["Workshops", "Technical Workshop Report"],
  ["Seminars", "Seminar Report"],
  ["Conferences", "Conference Report"],
  ["Faculty Development Programs", "Faculty Development Program Report"],
  ["Hackathons", "Hackathon Report"],
  ["Institutional events", "Institutional Academic Standard"],
];

const STAGES = [
  {
    icon: Upload,
    title: "Upload Documents",
    text: "Schedules, attendance sheets, feedback files, and speaker notes enter one event workspace.",
  },
  {
    icon: ScanSearch,
    title: "Understand Context",
    text: "The draft is written from the passages in those files, section by section.",
  },
  {
    icon: ShieldCheck,
    title: "Verify Evidence",
    text: "Each fact stays attached to a source. Conflicts and missing fields stay visible.",
  },
  {
    icon: BarChart3,
    title: "Analyze Insights",
    text: "Attendance and feedback charts are calculated from the uploaded sheets.",
  },
  {
    icon: FileOutput,
    title: "Generate Reports",
    text: "The finished report can be edited, then exported as PDF, DOCX, HTML, or ZIP.",
  },
];

function useInView(threshold = 0.28, { once = true } = {}) {
  const ref = useRef(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    const node = ref.current;
    if (!node || (once && seen)) return undefined;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches) {
      setSeen(true);
      return undefined;
    }
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        setSeen(true);
        if (once) observer.disconnect();
      } else if (!once) {
        setSeen(false);
      }
    }, { threshold });
    observer.observe(node);
    return () => observer.disconnect();
  }, [once, seen, threshold]);
  return [ref, seen];
}

export default function LandingPage({ authed = false, onLogout }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const [heroRef, heroLive] = useInView(0.2, { once: false });
  const [flowRef, flowLive] = useInView(0.35);
  const [transformRef, transformLive] = useInView(0.3);
  const [featureRef, featureLive] = useInView(0.2, { once: false });
  const createHref = authed ? "/events/new" : "/signup";
  const studioHref = authed ? "/templates" : "/signin?next=%2Ftemplates";
  const workspaceHref = authed ? "/dashboard" : "/signin?next=%2Fdashboard";
  const templates = OCCASIONS.map(([label, name]) => ({
    label,
    template: STANDARD_TEMPLATES.find((item) => item.name === name),
  })).filter((item) => item.template);

  const closeMenu = () => setMenuOpen(false);

  return (
    <div className="marketing">
      <header className="site-nav">
        <Link to="/" aria-label="EventScribe AI home" onClick={closeMenu}><Wordmark light /></Link>
        <button
          type="button"
          className="btn btn-secondary nav-toggle"
          aria-expanded={menuOpen}
          aria-controls="site-menu"
          onClick={() => setMenuOpen((open) => !open)}
        >
          {menuOpen ? "Close" : "Menu"}
        </button>
        <div id="site-menu" className={`nav-panel${menuOpen ? " is-open" : ""}`}>
          <nav className="site-links" aria-label="Product">
            {NAV.map(([label, href]) => (
              <a key={label} href={href} onClick={closeMenu}>{label}</a>
            ))}
          </nav>
          <div className="site-actions">
            {authed ? (
              <>
                <Link to="/dashboard" className="btn btn-secondary" onClick={closeMenu}>Dashboard</Link>
                <button type="button" className="btn btn-primary" onClick={onLogout}>Log out</button>
              </>
            ) : (
              <>
                <Link to="/signin" className="btn btn-secondary" onClick={closeMenu}>Sign In</Link>
                <Link to="/signup" className="btn btn-primary" onClick={closeMenu}>Get Started</Link>
              </>
            )}
          </div>
        </div>
      </header>

      <section className="hero" ref={heroRef}>
        <div className="hero-copy">
          <p className="eyebrow">Intelligent institutional reporting</p>
          <h1>
            <span className="line-light">Beyond Documentation.</span>{" "}
            <span className="line-frost">Towards Intelligence.</span>
          </h1>
          <p className="hero-lede">
            Transform event information into precise, evidence-backed reports — thoughtfully crafted for academic excellence.
          </p>
          <div className="hero-actions">
            <Link to={createHref} className="btn btn-moon">Create a Report</Link>
            <a href="#workflow" className="btn btn-ghost">Explore Workflow</a>
          </div>
        </div>
        <div className={`hero-stage${heroLive ? " is-live" : ""}`} aria-hidden="true">
          <p className="hero-chip chip-verify"><span /> Evidence checked</p>
          <article className="hero-doc">
            <header>
              <em>Department of Computer Science</em>
              <strong>Research Writing Workshop</strong>
              <span>Demonstration report</span>
            </header>
            <p>The session record stays tied to the programme brief.<sup>1</sup></p>
            <p className="cite">Source 1 · programme brief, venue line</p>
            <div className="hero-bars">
              <b style={{ height: "70%" }} />
              <b style={{ height: "46%" }} />
              <b style={{ height: "58%" }} />
              <b style={{ height: "32%" }} />
            </div>
            <footer>
              <span>PDF</span>
              <span>DOCX</span>
            </footer>
          </article>
          <p className="hero-chip chip-source">Citation [1]</p>
        </div>
      </section>

      <section className="band" id="problem" ref={transformRef}>
        <h2>From scattered information to structured intelligence.</h2>
        <div className={`transform${transformLive ? " is-live" : ""}`}>
          <article>
            <h3>Raw event documents</h3>
            <ul>
              <li>Event schedule</li>
              <li>Attendance record</li>
              <li>Feedback file</li>
              <li>Speaker information</li>
              <li>Supporting documents</li>
            </ul>
          </article>
          <article>
            <h3>Intelligent processing</h3>
            <ol>
              <li>Read the uploaded files</li>
              <li>Keep each fact with its source</li>
              <li>Calculate attendance and feedback</li>
            </ol>
          </article>
          <article className="transform-report">
            <h3>Professional report</h3>
            <p>Overview, proceedings, participation, and a closing note, ready to review and export.</p>
          </article>
        </div>
      </section>

      <section className="band band-soft" id="workflow" ref={flowRef}>
        <h2>Intelligence at every step.</h2>
        <ol className={`workflow${flowLive ? " is-live" : ""}`}>
          {STAGES.map((stage, index) => {
            const Icon = stage.icon;
            return (
              <li key={stage.title} style={{ "--i": index }}>
                <span className="stage-index">{index + 1}</span>
                <Icon size={20} aria-hidden="true" />
                <h3>{stage.title}</h3>
                <p>{stage.text}</p>
              </li>
            );
          })}
        </ol>
      </section>

      <section className="band" id="features" ref={featureRef}>
        <h2>Precision built into every detail.</h2>
        <div className={`bento${featureLive ? " is-live" : ""}`}>
          <article className="bento-wide">
            <h3>Evidence-Grounded AI</h3>
            <p>Draft paragraphs cite the uploaded passage they came from.</p>
            <div className="scan-sheet" aria-hidden="true">
              <span className="scan-line" />
              <em>Highlighted passage</em>
              <small>Citation [1]</small>
            </div>
          </article>
          <article>
            <h3>Verification Center</h3>
            <p>Confirmed facts, matching sources, and fields that are still missing.</p>
            <ul className="verify-list" aria-hidden="true">
              <li><span className="mark" /> Venue matched</li>
              <li><span className="mark" /> Date matched</li>
              <li className="missing">Attendance sheet missing</li>
            </ul>
          </article>
          <article>
            <h3>Intelligent Analytics</h3>
            <p>Attendance and feedback, drawn from the sheets you upload.</p>
            <div className="mini-chart" aria-hidden="true">
              <div><b /><span>Present</span></div>
              <div><b /><span>Feedback</span></div>
              <div><b /><span>Sessions</span></div>
            </div>
          </article>
          <article>
            <h3>Template Studio</h3>
            <p>Standard outlines, a college reference file, or a section list you write.</p>
            <div className="layer-cards" aria-hidden="true">
              <span>Academic</span>
              <span>Workshop</span>
              <span>Seminar</span>
            </div>
          </article>
          <article>
            <h3>Report Editing</h3>
            <p>Revise the wording, then check formatting before export.</p>
            <div className="editor-preview" aria-hidden="true">
              <span>B</span><span>I</span><span>Align</span>
              <p>Selected sentence stays in the section you opened.</p>
            </div>
          </article>
          <article>
            <h3>Flexible Exports</h3>
            <p>Download the report as PDF, DOCX, HTML, or a ZIP of the event files.</p>
            <div className="export-row" aria-hidden="true">
              <span>PDF</span><span>DOCX</span><span>HTML</span><span>ZIP</span>
            </div>
          </article>
        </div>
      </section>

      <section className="band band-soft" id="templates">
        <div className="section-head">
          <h2>Designed for every academic occasion.</h2>
          <Link to={studioHref} className="btn btn-secondary">Open Template Studio</Link>
        </div>
        <div className="occasion-grid">
          {templates.map(({ label, template }) => (
            <article key={label} className="occasion-card">
              <MiniReport template={template} quiet />
              <h3>{label}</h3>
            </article>
          ))}
        </div>
      </section>

      <section className="band" id="workspace">
        <h2>Your entire reporting workflow, beautifully organized.</h2>
        <div className="workspace-frame">
          <aside>
            <strong>EventScribe AI</strong>
            <span>Dashboard</span>
            <span>New Event Report</span>
            <span>Template Studio</span>
            <span>Report Archive</span>
            <span>Settings &amp; Usage</span>
          </aside>
          <div>
            <p className="workspace-kicker">Event workspace</p>
            <ul>
              <li>Verification Center</li>
              <li>Analytics</li>
              <li>Report Editor</li>
            </ul>
            <Link to={workspaceHref} className="btn btn-primary">Open the workspace</Link>
          </div>
        </div>
      </section>

      <section className="closing">
        <h2>Make every event a lasting record.</h2>
        <p>Create reports that reflect the quality, precision, and significance of your institutional events.</p>
        <div className="hero-actions">
          <Link to={createHref} className="btn btn-moon">Get Started with EventScribe AI</Link>
          {authed ? (
            <Link to="/dashboard" className="btn btn-ghost">Dashboard</Link>
          ) : (
            <Link to="/signin" className="btn btn-ghost">Sign In</Link>
          )}
        </div>
      </section>

      <footer className="site-footer">
        <div>
          <Wordmark light />
          <p>Institutional reports grounded in the documents you upload.</p>
        </div>
        <nav aria-label="Footer">
          <a href="#features">Features</a>
          <a href="#workflow">How It Works</a>
          <a href="#templates">Templates</a>
          {authed ? <Link to="/dashboard">Dashboard</Link> : <Link to="/signin">Sign In</Link>}
          <Link to={createHref}>Get Started</Link>
        </nav>
        <p>© {new Date().getFullYear()} EventScribe AI</p>
      </footer>
    </div>
  );
}
