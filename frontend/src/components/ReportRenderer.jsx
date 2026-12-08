import React from "react";
import { AlertCircle } from "lucide-react";
import { api } from "../api/client";

function buildRefIndex(documentModel) {
  const byFile = {};
  const order = [];

  (documentModel.sources_appendix || []).forEach((s) => {
    const fname = (s.filename || "").trim();
    if (!fname) return;
    if (!byFile[fname]) {
      byFile[fname] = {
        filename: fname,
        category: (s.category || "general").replace("_", " "),
        pages: String(s.pages || "1"),
        locators: new Set(),
        sampleRef: null,
      };
      order.push(fname);
    }
  });

  (documentModel.sections || []).forEach((sec) => {
    (sec.evidence_refs || []).forEach((ev) => {
      const fname = (ev.filename || "").trim();
      if (!fname) return;
      if (!byFile[fname]) {
        byFile[fname] = {
          filename: fname,
          category: "source",
          pages: "1",
          locators: new Set(),
          sampleRef: ev,
        };
        order.push(fname);
      }
      if (!byFile[fname].sampleRef) byFile[fname].sampleRef = ev;
      if (ev.page_or_row) byFile[fname].locators.add(ev.page_or_row);
    });
  });

  const nameToNum = {};
  const list = order.map((fname, idx) => {
    const num = idx + 1;
    nameToNum[fname] = num;
    const entry = byFile[fname];
    const locs = Array.from(entry.locators);
    return {
      num,
      filename: fname,
      category: entry.category,
      locators: locs.length ? locs.slice(0, 5).join(", ") : `${entry.pages} page(s)/row(s)`,
      sampleRef: entry.sampleRef,
    };
  });

  return { list, nameToNum };
}

function cleanTextForPreview(text, nameToNum) {
  if (!text) return "";
  let out = text.replace(/【\s*(\d+)\s*】/g, "[$1]");
  out = out.replace(/\s*\[Not provided\s*[–-]\s*add[^\]]*\]/gi, "");
  out = out.replace(/\s*\[Not provided\s*[–-]\s*upload[^\]]*\]/gi, "");
  out = out.replace(/\s*\[Not provided\]/gi, "");
  out = out.replace(/\s+\./g, ".");
  out = out
    .split("\n")
    .filter(
      (ln) =>
        !ln.trim().startsWith("Verification Advisory —") &&
        !ln.trim().startsWith("Missing Information Notice:")
    )
    .join("\n");

  Object.entries(nameToNum)
    .sort((a, b) => b[0].length - a[0].length)
    .forEach(([fname, num]) => {
      const esc = fname.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
      out = out.replace(new RegExp(`[\\[\\(【]\\s*${esc}(?:\\s*[·,|]\\s*[^\\]\\)】]*)?\\s*[\\]\\)】]`, "g"), `[${num}]`);
      out = out.replace(new RegExp(`\\b${esc}\\b`, "g"), `[${num}]`);
    });

  out = out.replace(/(\[\d+\])(?:\s*\1)+/g, "$1");
  return out;
}

function renderInlineMarkdown(text, refList, onSelectEvidence) {
  const parts = text.split(/(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`|\[\d+\])/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <em key={idx}>{part.slice(1, -1)}</em>;
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return <code key={idx}>{part.slice(1, -1)}</code>;
    }
    const citeMatch = part.match(/^\[(\d+)\]$/);
    if (citeMatch) {
      const n = Number(citeMatch[1]);
      const item = refList.find((r) => r.num === n);
      return (
        <sup key={idx}>
          <button
            type="button"
            onClick={() => item?.sampleRef && onSelectEvidence && onSelectEvidence(item.sampleRef)}
            title={item ? `${item.filename} (${item.locators})` : `Reference [${n}]`}
            style={{
              background: "none",
              border: "none",
              padding: "0 1px",
              color: "#2b6cb0",
              fontWeight: 700,
              fontSize: 10,
              cursor: item?.sampleRef ? "pointer" : "default",
            }}
          >
            [{n}]
          </button>
        </sup>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function renderMarkdownBlocks(text, primaryColor, refList, onSelectEvidence) {
  const lines = text.split("\n");
  const elements = [];
  let i = 0;

  while (i < lines.length) {
    const trimmed = lines[i].trim();
    if (!trimmed) {
      i += 1;
      continue;
    }

    const hm = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (hm) {
      elements.push(
        <h3
          key={`h-${i}`}
          style={{
            fontFamily: "var(--font-sans)",
            fontSize: 14,
            fontWeight: 700,
            color: primaryColor,
            margin: "12px 0 6px",
          }}
        >
          {renderInlineMarkdown(hm[2], refList, onSelectEvidence)}
        </h3>
      );
      i += 1;
      continue;
    }

    if (trimmed.startsWith("|") && trimmed.slice(1).includes("|")) {
      const tlines = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        tlines.push(lines[i].trim());
        i += 1;
      }
      if (tlines.length >= 2) {
        const headers = tlines[0].replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());
        const startRow = /^\|?[\s:\-|]+\|?$/.test(tlines[1]) ? 2 : 1;
        const rows = tlines.slice(startRow).map((r) => r.replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim()));
        elements.push(
          <div key={`t-${i}`} className="table-wrap" style={{ margin: "10px 0", fontFamily: "var(--font-sans)" }}>
            <table className="data-table" style={{ border: "1px solid #cbd5e1" }}>
              <thead>
                <tr>
                  {headers.map((h, hi) => (
                    <th key={hi} style={{ background: primaryColor, color: "#fff" }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r, ri) => (
                  <tr key={ri}>
                    {r.map((c, ci) => (
                      <td key={ci}>{renderInlineMarkdown(c, refList, onSelectEvidence)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
        continue;
      }
    }

    if (/^(?:[-*•])\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length) {
        const cur = lines[i].trim();
        if (!cur && i + 1 < lines.length && /^(?:[-*•])\s+/.test(lines[i + 1].trim())) {
          i += 1;
          continue;
        }
        if (!/^(?:[-*•])\s+/.test(cur)) break;
        items.push(cur.replace(/^(?:[-*•])\s+/, ""));
        i += 1;
      }
      elements.push(
        <ul key={`ul-${i}`} style={{ margin: "6px 0 12px 20px", paddingLeft: 6, lineHeight: 1.65 }}>
          {items.map((it, idx) => (
            <li key={idx} style={{ marginBottom: 4 }}>{renderInlineMarkdown(it, refList, onSelectEvidence)}</li>
          ))}
        </ul>
      );
      continue;
    }

    if (/^\d+\.\s+/.test(trimmed)) {
      const items = [];
      while (i < lines.length) {
        const cur = lines[i].trim();
        if (!cur && i + 1 < lines.length && /^\d+\.\s+/.test(lines[i + 1].trim())) {
          i += 1;
          continue;
        }
        if (!/^\d+\.\s+/.test(cur)) break;
        items.push(cur.replace(/^\d+\.\s+/, ""));
        i += 1;
      }
      elements.push(
        <ol key={`ol-${i}`} style={{ margin: "6px 0 12px 20px", paddingLeft: 6, lineHeight: 1.65 }}>
          {items.map((it, idx) => (
            <li key={idx} style={{ marginBottom: 4 }}>{renderInlineMarkdown(it, refList, onSelectEvidence)}</li>
          ))}
        </ol>
      );
      continue;
    }

    const pLines = [trimmed];
    i += 1;
    while (i < lines.length) {
      const nxt = lines[i].trim();
      if (
        !nxt ||
        /^(#{1,4})\s+/.test(nxt) ||
        /^(?:[-*•])\s+/.test(nxt) ||
        /^\d+\.\s+/.test(nxt) ||
        (nxt.startsWith("|") && nxt.slice(1).includes("|"))
      ) {
        break;
      }
      pLines.push(nxt);
      i += 1;
    }
    elements.push(
      <p key={`p-${i}`} style={{ margin: "0 0 10px", fontSize: 14.5, lineHeight: 1.65, textAlign: "justify" }}>
        {renderInlineMarkdown(pLines.join(" "), refList, onSelectEvidence)}
      </p>
    );
  }
  return elements;
}

function A4Sheet({ pageNumber, totalPages, branding, isCover = false, children }) {
  const primaryColor = branding.primary_color || "#1e3a5f";
  return (
    <div
      className="a4-sheet"
      style={{
        background: "#fff",
        border: "1px solid var(--border-medium)",
        borderRadius: 6,
        boxShadow: "0 6px 20px rgba(15, 23, 42, 0.08)",
        padding: "20mm 18mm",
        maxWidth: "210mm",
        width: "100%",
        margin: "0 auto 20px",
        display: "flex",
        flexDirection: "column",
        minHeight: isCover ? "250mm" : "auto",
        fontFamily: branding.font_family || "var(--font-serif)",
        color: "#141c24",
      }}
    >
      {!isCover && (
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            fontSize: 11,
            color: "#64748b",
            borderBottom: "1px solid #e2e8f0",
            paddingBottom: 6,
            marginBottom: 18,
            fontFamily: "var(--font-sans)",
          }}
        >
          <span>{branding.institution_name || "Institution"}</span>
          <span>{branding.header_text || "Official Institutional Event Report"}</span>
        </div>
      )}

      <div style={{ flex: 1 }}>{children}</div>

      <div
        style={{
          marginTop: 28,
          paddingTop: 8,
          borderTop: "1px solid #e2e8f0",
          display: "flex",
          justifyContent: "space-between",
          fontSize: 11,
          color: "#64748b",
          fontFamily: "var(--font-sans)",
        }}
      >
        <span>{branding.footer_text || "EventScribe AI"}</span>
        <strong style={{ color: primaryColor }}>
          Page {pageNumber} of {totalPages}
        </strong>
      </div>
    </div>
  );
}

export default function ReportRenderer({ documentModel, reportStatus = "draft", onSelectEvidence }) {
  if (!documentModel) return null;
  const branding = documentModel.branding || {};
  const primaryColor = branding.primary_color || "#1e3a5f";
  const accentColor = branding.accent_color || "#2b6cb0";

  const { list: refList, nameToNum } = buildRefIndex(documentModel);
  const cleanMeta = (documentModel.metadata_table || []).filter(
    (r) => !String(r.value || "").toLowerCase().includes("[not provided")
  );

  const sections = documentModel.sections || [];
  const chunkSize = 3;
  const contentPages = [];
  for (let i = 0; i < sections.length; i += chunkSize) {
    contentPages.push(sections.slice(i, i + chunkSize));
  }
  const totalPages = 1 + Math.max(1, contentPages.length);

  return (
    <div style={{ background: "#e2e8f0", padding: "20px 12px", borderRadius: 10 }}>
      {/* Page 1: Institutional Cover Page */}
      <A4Sheet pageNumber={1} totalPages={totalPages} branding={branding} isCover>
        <div style={{ height: 5, background: primaryColor, marginBottom: 14 }} />
        <div
          style={{
            fontFamily: "var(--font-sans)",
            fontSize: 13,
            fontWeight: 700,
            color: primaryColor,
            textTransform: "uppercase",
            letterSpacing: "0.05em",
            marginBottom: 4,
          }}
        >
          {branding.institution_name || "Department of Computer Science & Engineering"}
        </div>
        <div style={{ fontFamily: "var(--font-sans)", fontSize: 12, color: "#64748b", marginBottom: 14 }}>
          {branding.header_text || "Official Institutional Event Report"}
        </div>

        <span
          className="badge badge-info"
          style={{ fontFamily: "var(--font-sans)", textTransform: "uppercase", marginBottom: 12 }}
        >
          {documentModel.category?.replace("_", " ")} · {documentModel.writing_style} style
        </span>

        <h1 style={{ margin: "10px 0 8px", fontSize: 28, color: primaryColor, lineHeight: 1.22 }}>
          {documentModel.title}
        </h1>
        <p style={{ margin: "0 0 18px", fontSize: 14, color: "#4a5568", fontFamily: "var(--font-sans)" }}>
          {documentModel.subtitle}
        </p>

        {documentModel.mock_banner ? (
          <div className="mock-banner" style={{ fontFamily: "var(--font-sans)" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <AlertCircle size={16} />
              <span>{documentModel.mock_banner} — Deterministic preview output.</span>
            </div>
          </div>
        ) : (
          reportStatus !== "final" && (
            <div
              style={{
                fontFamily: "var(--font-sans)",
                background: "#f1f5f9",
                border: "1px solid #cbd5e1",
                color: "#475569",
                padding: "7px 12px",
                borderRadius: 6,
                fontSize: 12,
                fontWeight: 600,
                marginBottom: 14,
              }}
            >
              DRAFT REPORT — Pending final coordinator approval.
            </div>
          )
        )}

        {cleanMeta.length > 0 && (
          <div style={{ marginTop: 16, fontFamily: "var(--font-sans)" }}>
            <h3 style={{ fontSize: 14, color: primaryColor, margin: "0 0 8px" }}>
              Verified Event Metadata
            </h3>
            <table className="data-table" style={{ border: "1px solid #cbd5e1" }}>
              <tbody>
                {cleanMeta.map((row, idx) => (
                  <tr key={idx}>
                    <th
                      style={{
                        width: "32%",
                        background: primaryColor,
                        color: "#fff",
                        border: "1px solid #cbd5e1",
                      }}
                    >
                      {row.field}
                    </th>
                    <td style={{ border: "1px solid #cbd5e1" }}>{row.value}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </A4Sheet>

      {/* Pages 2..N: Paginated A4 Content Sheets */}
      {contentPages.map((pageSections, pIdx) => {
        const isLastPage = pIdx === contentPages.length - 1;
        return (
          <A4Sheet
            key={pIdx}
            pageNumber={pIdx + 2}
            totalPages={totalPages}
            branding={branding}
          >
            {pageSections.map((sec) => {
              const cleaned = cleanTextForPreview(sec.content, nameToNum);
              return (
                <section key={sec.id} style={{ marginBottom: 24 }}>
                  <h2
                    style={{
                      fontSize: 17,
                      color: primaryColor,
                      borderBottom: `1.5px solid ${accentColor}`,
                      paddingBottom: 5,
                      marginBottom: 10,
                    }}
                  >
                    {sec.title}
                  </h2>

                  {renderMarkdownBlocks(cleaned, primaryColor, refList, onSelectEvidence)}

                  {sec.table_data?.headers && (
                    <div className="table-wrap" style={{ margin: "12px 0", fontFamily: "var(--font-sans)" }}>
                      <table className="data-table" style={{ border: "1px solid #cbd5e1" }}>
                        <thead>
                          <tr>
                            {sec.table_data.headers.map((h, i) => (
                              <th
                                key={i}
                                style={{ background: primaryColor, color: "#fff", border: "1px solid #cbd5e1" }}
                              >
                                {h}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {(sec.table_data.rows || []).map((r, rIdx) => (
                            <tr key={rIdx} style={{ background: rIdx % 2 === 1 ? "#f8fafc" : "#fff" }}>
                              {r.map((cell, cIdx) => (
                                <td key={cIdx} style={{ border: "1px solid #cbd5e1" }}>
                                  {cell}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}

                  {sec.chart_path && (
                    <div
                      style={{
                        margin: "14px 0",
                        padding: 10,
                        textAlign: "center",
                        border: "1px solid #e2e8f0",
                        borderRadius: 6,
                      }}
                    >
                      <img
                        src={api.getAssetUrl(sec.chart_path)}
                        alt={sec.title}
                        style={{ maxWidth: "100%", maxHeight: 260, width: "auto", height: "auto" }}
                      />
                    </div>
                  )}

                  {sec.image_paths?.length > 0 && (
                    <div className="grid-2" style={{ margin: "12px 0" }}>
                      {sec.image_paths.map((imgRel, idx) => (
                        <div
                          key={idx}
                          style={{ border: "1px solid #e2e8f0", borderRadius: 6, padding: 8, textAlign: "center" }}
                        >
                          <img
                            src={api.getAssetUrl(imgRel)}
                            alt={`Event evidence ${idx + 1}`}
                            style={{ maxWidth: "100%", maxHeight: 180, width: "auto", height: "auto" }}
                          />
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              );
            })}

            {isLastPage && (
              <>
                {refList.length > 0 && (
                  <section style={{ marginTop: 18, fontFamily: "var(--font-sans)" }}>
                    <h2
                      style={{
                        fontSize: 16,
                        color: primaryColor,
                        borderBottom: `1.5px solid ${accentColor}`,
                        paddingBottom: 4,
                        marginBottom: 10,
                      }}
                    >
                      Source References
                    </h2>
                    <table className="data-table" style={{ border: "1px solid #cbd5e1" }}>
                      <thead>
                        <tr>
                          <th style={{ background: primaryColor, color: "#fff", width: 52 }}>Ref</th>
                          <th style={{ background: primaryColor, color: "#fff" }}>Source Document</th>
                          <th style={{ background: primaryColor, color: "#fff" }}>Document Type</th>
                          <th style={{ background: primaryColor, color: "#fff" }}>Pages / Row Ranges</th>
                        </tr>
                      </thead>
                      <tbody>
                        {refList.map((s) => (
                          <tr key={s.num}>
                            <td><strong>[{s.num}]</strong></td>
                            <td>
                              {s.sampleRef ? (
                                <button
                                  type="button"
                                  onClick={() => onSelectEvidence && onSelectEvidence(s.sampleRef)}
                                  style={{
                                    background: "none",
                                    border: "none",
                                    padding: 0,
                                    color: "#2b6cb0",
                                    textDecoration: "underline",
                                    cursor: "pointer",
                                    fontWeight: 600,
                                    textAlign: "left",
                                  }}
                                >
                                  {s.filename}
                                </button>
                              ) : (
                                s.filename
                              )}
                            </td>
                            <td style={{ textTransform: "capitalize" }}>{s.category}</td>
                            <td>{s.locators}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </section>
                )}

                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "1fr 1fr",
                    gap: 32,
                    marginTop: 32,
                    paddingTop: 18,
                    borderTop: "1px solid #cbd5e1",
                    fontFamily: "var(--font-sans)",
                    fontSize: 12.5,
                  }}
                >
                  <div>
                    <div style={{ borderTop: "1px solid #475569", width: 200, paddingTop: 6, marginTop: 24 }}>
                      <strong>{branding.signature_left_label || "Event Coordinator"}</strong>
                      <div>{branding.signature_left_name || ""}</div>
                    </div>
                  </div>
                  <div>
                    <div style={{ borderTop: "1px solid #475569", width: 200, paddingTop: 6, marginTop: 24 }}>
                      <strong>{branding.signature_right_label || "Head of Department"}</strong>
                      <div>{branding.signature_right_name || ""}</div>
                    </div>
                  </div>
                </div>
              </>
            )}
          </A4Sheet>
        );
      })}
    </div>
  );
}
