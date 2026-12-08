import base64
import html
import mimetypes
from pathlib import Path

from ..config import settings
from ..models import ReportDocumentModel
from .report_formatter import (
    build_source_reference_index,
    clean_report_text,
    markdown_to_safe_html,
    sanitize_missing_placeholders,
)


def _resolve_asset_path(rel_path: str | None) -> Path | None:
    if not rel_path:
        return None
    candidate = settings.data_path / rel_path
    return candidate if candidate.exists() else None


def _img_src(rel_path: str | None, embed_base64: bool) -> str | None:
    p = _resolve_asset_path(rel_path)
    if not p:
        return None
    if not embed_base64:
        return f"/api/data/{rel_path}"
    mime, _ = mimetypes.guess_type(str(p))
    mime = mime or "image/png"
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _esc(val: str) -> str:
    return html.escape(val or "")


def _css_str(val: str) -> str:
    return (val or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def render_report_html(
    model: ReportDocumentModel,
    embed_base64: bool = True,
    report_status: str = "draft",
    include_audit_appendix: bool = False,
) -> str:
    """Single source-of-truth A4 HTML/CSS renderer shared by PDF generation and A4 HTML preview."""
    b = model.branding
    fmt = model.document_format
    primary = fmt.accent_color or b.primary_color or "#1E3A5F"
    accent = b.accent_color or "#2B6CB0"
    font_family = fmt.font_family or "Times New Roman"
    sans_stack = "'Inter', 'Segoe UI', Arial, sans-serif"
    body_font = f"'{_css_str(font_family)}', Georgia, 'Times New Roman', serif"
    if font_family.lower() in {"arial", "calibri"}:
        body_font = f"'{_css_str(font_family)}', 'Segoe UI', Arial, sans-serif"
    is_final = report_status == "final"
    page_w, page_h = ("210mm", "297mm") if fmt.page_size != "Letter" else ("215.9mm", "279.4mm")
    if fmt.orientation == "landscape":
        page_w, page_h = page_h, page_w
    page_name = "letter" if fmt.page_size == "Letter" else "A4"
    if fmt.orientation == "landscape":
        page_name += " landscape"
    mt = f"{fmt.margin_top_in * 25.4:.1f}mm"
    mb = f"{fmt.margin_bottom_in * 25.4:.1f}mm"
    ml = f"{fmt.margin_left_in * 25.4:.1f}mm"
    mr = f"{fmt.margin_right_in * 25.4:.1f}mm"
    institution = fmt.header_institution or b.institution_name
    department = fmt.header_department
    header_text = fmt.header_text or b.header_text
    footer_text = fmt.footer_text or b.footer_text
    header_line = " · ".join(part for part in (institution, department, header_text) if part)
    border_css = "none"
    if fmt.border == "page":
        border_css = f"{fmt.border_width_pt}pt {fmt.border_line} {fmt.border_color}"
    elif fmt.border == "top":
        border_css = f"{fmt.border_width_pt}pt {fmt.border_line} {fmt.border_color}"
    page_num_css = '"Page " counter(page) " of " counter(pages)' if fmt.show_page_numbers else '""'

    ref_index, name_to_num = build_source_reference_index(model)

    notices_html = ""
    if model.mock_banner:
        notices_html += f'<div class="mock-banner">NOTICE: {_esc(model.mock_banner)} — Deterministic preview output.</div>'
    elif not is_final:
        notices_html += '<div class="draft-banner">DRAFT REPORT — Pending final coordinator approval.</div>'

    meta_rows_list = []
    for r in model.metadata_table:
        raw_val = str(r.get("value", "") or "")
        # Omit internal missing-field prompts from final report metadata
        if "[not provided" in raw_val.lower():
            continue
        meta_rows_list.append(f"<tr><th>{_esc(r.get('field', ''))}</th><td>{_esc(sanitize_missing_placeholders(raw_val, is_final=True))}</td></tr>")
    meta_rows = "\n".join(meta_rows_list)

    sections_html = []
    for sec in model.sections:
        cleaned_content = clean_report_text(sec.content, name_to_num, is_final=is_final)
        body_html = markdown_to_safe_html(cleaned_content)
        sec_align = sec.align or fmt.body_align

        tbl_html = ""
        if sec.table_data and sec.table_data.get("headers"):
            ths = "".join(f"<th>{_esc(str(h))}</th>" for h in sec.table_data["headers"])
            trs = "".join(
                "<tr>" + "".join(f"<td>{_esc(str(c))}</td>" for c in row) + "</tr>"
                for row in (sec.table_data.get("rows") or [])
            )
            tbl_html = f'<table class="data-table"><thead><tr>{ths}</tr></thead><tbody>{trs}</tbody></table>'

        chart_html = ""
        if sec.chart_path:
            c_src = _img_src(sec.chart_path, embed_base64)
            if c_src:
                chart_html = f'<div class="figure-box"><img src="{c_src}" alt="{_esc(sec.title)} chart" /></div>'

        imgs_html = ""
        if sec.image_paths:
            cards = []
            for img_rel in sec.image_paths:
                i_src = _img_src(img_rel, embed_base64)
                if i_src:
                    cards.append(
                        f'<div class="photo-card"><img src="{i_src}" alt="Event evidence" /><div class="caption">{_esc(Path(img_rel).name)}</div></div>'
                    )
            if cards:
                imgs_html = f'<div class="photo-grid">{"".join(cards)}</div>'

        sections_html.append(
            f"""
            <section class="report-section" style="text-align: {_css_str(sec_align)};">
              <h2>{_esc(sec.title)}</h2>
              {body_html}
              {tbl_html}
              {chart_html}
              {imgs_html}
            </section>
            """
        )

    sources_html = ""
    if ref_index:
        s_rows = "".join(
            f'<tr><td style="width:52px; font-weight:700;">[{_esc(s["num"])}]</td><td>{_esc(s["filename"])}</td><td>{_esc(s["category"].title())}</td><td>{_esc(s["locators"])}</td></tr>'
            for s in ref_index
        )
        sources_html = f"""
        <section class="report-section" id="source-references">
          <h2>Source References</h2>
          <table class="data-table">
            <thead><tr><th>Ref</th><th>Source Document</th><th>Document Type</th><th>Pages / Row Ranges</th></tr></thead>
            <tbody>{s_rows}</tbody>
          </table>
        </section>
        """

    audit_html = ""
    if include_audit_appendix:
        audit_rows = []
        for sec in model.sections:
            for ev in sec.evidence_refs or []:
                ref_n = name_to_num.get(ev.filename, "-")
                audit_rows.append(
                    f"<tr><td>[{ref_n}] {_esc(ev.filename)}</td><td>{_esc(ev.page_or_row or 'Excerpt')}</td><td>{_esc(ev.excerpt[:220])}</td></tr>"
                )
        if audit_rows:
            audit_html = f"""
            <section class="report-section" style="page-break-before: always;">
              <h2>Institutional Audit Appendix — Retrieved Evidence Passages</h2>
              <table class="data-table">
                <thead><tr><th>Source</th><th>Location</th><th>Retrieved Excerpt</th></tr></thead>
                <tbody>{"".join(audit_rows[:25])}</tbody>
              </table>
            </section>
            """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{_esc(model.title)}</title>
  <style>
    @page {{
      size: {page_name};
      margin: {mt} {mr} {mb} {ml};
      @top-center {{
        content: "{_css_str(header_line)}";
        font-family: {body_font};
        font-size: 9pt;
        color: #64748b;
      }}
      @bottom-center {{
        content: "{_css_str(footer_text)}";
        font-family: {body_font};
        font-size: 9pt;
        color: #64748b;
      }}
      @bottom-right {{
        content: {page_num_css};
        font-family: {body_font};
        font-size: 9pt;
        color: #475569;
      }}
    }}
    @page :first {{
      @top-left {{ content: none; }}
      @top-right {{ content: none; }}
    }}
    * {{ box-sizing: border-box; }}
    html {{
      background: #e2e8f0;
    }}
    body {{
      margin: 0;
      padding: 0;
      font-family: {body_font};
      font-size: {fmt.font_size_pt}pt;
      line-height: {fmt.line_spacing};
      color: {fmt.text_color};
      text-align: {fmt.body_align};
      background: #ffffff;
    }}
    @media screen {{
      body {{
        width: {page_w};
        max-width: calc(100vw - 24px);
        margin: 24px auto;
        padding: {mt} {mr} {mb} {ml};
        border: {border_css if fmt.border == "page" else "none"};
        border-top: {border_css if fmt.border == "top" else ("none" if fmt.border != "page" else border_css)};
        border-bottom: {f"{fmt.border_width_pt}pt {fmt.border_line} {fmt.border_color}" if fmt.border == "bottom" else ("none" if fmt.border != "page" else border_css)};
        box-shadow: 0 8px 30px rgba(15, 23, 42, 0.14);
        border-radius: 6px;
        overflow-x: hidden;
      }}
      .cover-page {{
        border-bottom: 2px dashed #cbd5e1;
        padding-bottom: 18mm;
        margin-bottom: 16mm;
      }}
    }}
    @media print {{
      html {{ background: #ffffff; }}
      body {{
        border: {border_css if fmt.border == "page" else "none"};
        border-top: {border_css if fmt.border == "top" else ("none" if fmt.border != "page" else border_css)};
        border-bottom: {f"{fmt.border_width_pt}pt {fmt.border_line} {fmt.border_color}" if fmt.border == "bottom" else ("none" if fmt.border != "page" else border_css)};
      }}
      .cover-page {{
        page-break-after: always;
        padding-top: 8mm;
      }}
    }}
    .cover-bar {{
      height: 5px;
      background: {primary};
      margin-bottom: 14px;
    }}
    .inst-header {{
      font-family: {sans_stack};
      font-size: 10.5pt;
      font-weight: 700;
      color: {primary};
      text-transform: uppercase;
      letter-spacing: 0.05em;
      margin-bottom: 4px;
    }}
    .doc-tag {{
      display: inline-block;
      font-family: {sans_stack};
      font-size: 8.5pt;
      font-weight: 600;
      color: {accent};
      background: #ebf4ff;
      padding: 3px 10px;
      border-radius: 999px;
      margin: 10px 0 12px;
      text-transform: uppercase;
    }}
    h1.cover-title {{
      font-size: {fmt.title_size_pt}pt;
      line-height: 1.25;
      color: {primary};
      margin: 0 0 8px;
      text-align: {fmt.title_align};
    }}
    .report-section p {{
      margin: 0 0 {fmt.space_after_pt}pt;
    }}
    .report-section h2 {{
      font-size: {fmt.heading1_size_pt}pt;
      color: {primary};
    }}
    .report-section h3 {{
      font-size: {fmt.heading2_size_pt}pt;
      color: {primary};
    }}
    p.cover-sub {{
      font-family: {sans_stack};
      font-size: 10.5pt;
      color: #4a5568;
      margin: 0 0 16px;
    }}
    .mock-banner {{
      font-family: {sans_stack};
      background: #fef3c7;
      border: 1px solid #f59e0b;
      color: #92400e;
      padding: 8px 12px;
      border-radius: 6px;
      font-size: 9pt;
      font-weight: 600;
      margin-bottom: 14px;
    }}
    .draft-banner {{
      font-family: {sans_stack};
      background: #f1f5f9;
      border: 1px solid #cbd5e1;
      color: #475569;
      padding: 6px 12px;
      border-radius: 6px;
      font-size: 8.5pt;
      font-weight: 600;
      margin-bottom: 14px;
    }}
    .meta-table {{
      width: 100%;
      border-collapse: collapse;
      font-family: {sans_stack};
      font-size: 9.5pt;
      margin-top: 10px;
    }}
    .meta-table th {{
      width: 32%;
      text-align: left;
      background: {primary};
      color: #ffffff;
      padding: 8px 10px;
      border: 1px solid #cbd5e1;
      font-weight: 600;
    }}
    .meta-table td {{
      padding: 8px 10px;
      border: 1px solid #cbd5e1;
      background: #ffffff;
    }}
    .report-section {{
      margin-bottom: 20px;
    }}
    .report-section h2 {{
      font-size: 13.5pt;
      color: {primary};
      border-bottom: 1.5px solid {accent};
      padding-bottom: 4px;
      margin: 18px 0 10px;
      page-break-after: avoid;
      break-after: avoid;
    }}
    .md-subhead {{
      font-family: {sans_stack};
      font-size: 11pt;
      font-weight: 700;
      color: {primary};
      margin: 12px 0 6px;
      page-break-after: avoid;
    }}
    .report-section p {{
      margin: 0 0 9px;
      text-align: inherit;
      orphans: 3;
      widows: 3;
    }}
    ul.md-list, ol.md-list {{
      margin: 6px 0 12px 20px;
      padding-left: 6px;
    }}
    ul.md-list li, ol.md-list li {{
      margin-bottom: 5px;
      text-align: inherit;
    }}
    sup.cite-ref {{
      font-family: {sans_stack};
      font-size: 7.5pt;
      font-weight: 600;
      color: {accent};
      margin-left: 1px;
    }}
    table.data-table {{
      width: 100%;
      border-collapse: collapse;
      margin: 10px 0 14px;
      font-family: {sans_stack};
      font-size: 9pt;
      break-inside: avoid;
    }}
    table.data-table thead th {{
      background: {primary};
      color: #ffffff;
      text-align: left;
      padding: 7px 9px;
      border: 1px solid #cbd5e1;
      font-weight: 600;
    }}
    table.data-table th,
    table.data-table td {{
      overflow-wrap: anywhere;
    }}
    table.data-table tbody td {{
      padding: 6px 9px;
      border: 1px solid #cbd5e1;
      vertical-align: top;
    }}
    table.data-table tbody tr:nth-child(even) td {{
      background: #f8fafc;
    }}
    .figure-box {{
      margin: 12px 0;
      padding: 8px;
      border: 1px solid #e2e8f0;
      border-radius: 6px;
      text-align: center;
      break-inside: avoid;
    }}
    .figure-box img {{
      max-width: 100%;
      max-height: 250px;
      height: auto;
      width: auto;
    }}
    .photo-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      margin: 10px 0;
      break-inside: avoid;
    }}
    .photo-card {{
      border: 1px solid #e2e8f0;
      border-radius: 6px;
      padding: 6px;
      text-align: center;
    }}
    .photo-card img {{
      max-width: 100%;
      max-height: 170px;
      height: auto;
      width: auto;
    }}
    .caption {{
      font-family: {sans_stack};
      font-size: 8pt;
      color: #64748b;
      margin-top: 4px;
    }}
    .sig-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 32px;
      margin-top: 28px;
      padding-top: 16px;
      border-top: 1px solid #cbd5e1;
      font-family: {sans_stack};
      font-size: 9.5pt;
      break-inside: avoid;
    }}
    .sig-line {{
      border-top: 1px solid #475569;
      width: 210px;
      padding-top: 5px;
      margin-top: 28px;
    }}
  </style>
</head>
<body>
  <div class="cover-page">
    <div class="cover-bar"></div>
    <div class="inst-header">{_esc(b.institution_name)}</div>
    <div style="font-family:{sans_stack}; font-size:9.5pt; color:#64748b;">{_esc(b.header_text)}</div>
    <h1 class="cover-title">{_esc(model.title)}</h1>
    <p class="cover-sub">{_esc(model.subtitle)}</p>
    {notices_html}
    <h3 style="font-family:{sans_stack}; font-size:11pt; color:{primary}; margin:16px 0 6px;">Verified Event Metadata</h3>
    <table class="meta-table">
      <tbody>{meta_rows}</tbody>
    </table>
  </div>

  {"".join(sections_html)}
  {sources_html}
  {audit_html}

  <div class="sig-grid">
    <div>
      <div class="sig-line">
        <strong>{_esc(b.signature_left_label)}</strong><br/>
        <span>{_esc(b.signature_left_name)}</span>
      </div>
    </div>
    <div>
      <div class="sig-line">
        <strong>{_esc(b.signature_right_label)}</strong><br/>
        <span>{_esc(b.signature_right_name)}</span>
      </div>
    </div>
  </div>
</body>
</html>
"""
