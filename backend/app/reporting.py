from __future__ import annotations

import io
import zipfile
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build_executive_pdf(org_name: str, summary: dict, risks: list, frameworks: list, findings: list, remediations: list) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"GRC360 Executive Report - {org_name}",
    )
    base = getSampleStyleSheet()
    title_st = ParagraphStyle("Title", parent=base["Title"], fontName="Helvetica-Bold", fontSize=18, textColor=colors.HexColor("#0F172A"), alignment=0)
    h2_st = ParagraphStyle("H2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=12, textColor=colors.HexColor("#1E3A8A"), spaceBefore=10, spaceAfter=4)
    body_st = ParagraphStyle("Body", parent=base["Normal"], fontName="Helvetica", fontSize=9.2, leading=13, textColor=colors.HexColor("#334155"))

    story = [
        Paragraph(f"GRC360 Executive Governance, Risk &amp; Compliance Report", title_st),
        Paragraph(f"Organization: <b>{escape(org_name)}</b> &nbsp;|&nbsp; Compliance Readiness Posture: <b>{summary['compliance_pct']}%</b>", body_st),
        Spacer(1, 6),
        Paragraph(
            "<i>Disclaimer: GRC360 supports compliance management and audit readiness; framework mappings require "
            "review by qualified personnel and do not constitute independent certification or SOC 2 attestation.</i>",
            body_st,
        ),
        Spacer(1, 6),
        Paragraph("1. Executive Metrics", h2_st),
    ]

    metrics_tbl = Table(
        [
            ["Total Risks", "Critical/High Risks", "Controls Implemented", "Open Findings", "Open Remediations"],
            [
                str(summary["total_risks"]),
                str(summary["high_risks"]),
                f"{summary['implemented_controls']}/{summary['total_controls']}",
                str(summary["open_findings"]),
                str(summary["open_remediations"]),
            ],
        ],
        colWidths=[34 * mm] * 5,
    )
    metrics_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(metrics_tbl)

    story.append(Paragraph("2. Top Enterprise Risks", h2_st))
    risk_rows = [["Code", "Title", "Inherent", "Residual", "Status"]]
    for r in risks[:10]:
        risk_rows.append([r.code, r.title[:48], str(r.inherent_score), str(r.residual_score), r.status])
    rt = Table(risk_rows, colWidths=[22 * mm, 82 * mm, 20 * mm, 20 * mm, 32 * mm])
    rt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(rt)

    story.append(Paragraph("3. Compliance Frameworks &amp; Remediation Actions", h2_st))
    rem_rows = [["Action Title", "Priority", "Due Date", "Status", "Auditor Verified"]]
    for rem in remediations[:8]:
        rem_rows.append([rem.title[:54], rem.priority, rem.due_date, rem.status, "Yes" if rem.verified_by_auditor else "No"])
    rmt = Table(rem_rows, colWidths=[72 * mm, 24 * mm, 26 * mm, 28 * mm, 26 * mm])
    rmt.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(rmt)

    doc.build(story)
    return buf.getvalue()


def _minimal_xlsx_fallback(sheets: dict[str, list[list[str]]]) -> bytes:
    """Pure-Python OOXML .xlsx generator used if openpyxl is not installed."""
    buf = io.BytesIO()
    sheet_names = list(sheets.keys())
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        ct_overrides = "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(1, len(sheet_names) + 1)
        )
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            f"{ct_overrides}</Types>",
        )
        zf.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>",
        )
        sheets_xml = "".join(
            f'<sheet name="{escape(name[:31])}" sheetId="{i}" r:id="rId{i}"/>'
            for i, name in enumerate(sheet_names, start=1)
        )
        zf.writestr(
            "xl/workbook.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<sheets>{sheets_xml}</sheets></workbook>",
        )
        wb_rels = "".join(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(sheet_names) + 1)
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            f"{wb_rels}</Relationships>",
        )
        for idx, name in enumerate(sheet_names, start=1):
            rows_xml = []
            for r_i, row in enumerate(sheets[name], start=1):
                cells = []
                for c_i, val in enumerate(row, start=1):
                    col_letter = chr(64 + c_i) if c_i <= 26 else f"A{chr(64 + c_i - 26)}"
                    cells.append(f'<c r="{col_letter}{r_i}" t="inlineStr"><is><t>{escape(str(val))}</t></is></c>')
                rows_xml.append(f'<row r="{r_i}">{"".join(cells)}</row>')
            zf.writestr(
                f"xl/worksheets/sheet{idx}.xml",
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                f'<sheetData>{"".join(rows_xml)}</sheetData></worksheet>',
            )
    return buf.getvalue()


def build_executive_xlsx(org_name: str, summary: dict, risks: list, controls: list, findings: list, remediations: list) -> bytes:
    sheets = {
        "Executive Summary": [
            ["Organization", org_name],
            ["Compliance Posture (%)", str(summary["compliance_pct"])],
            ["Total Risks", str(summary["total_risks"])],
            ["Critical/High Risks", str(summary["high_risks"])],
            ["Implemented Controls", f"{summary['implemented_controls']}/{summary['total_controls']}"],
            ["Open Audit Findings", str(summary["open_findings"])],
            ["Open Remediations", str(summary["open_remediations"])],
        ],
        "Risk Register": [["Code", "Title", "Category", "Likelihood", "Impact", "Inherent", "Residual", "Status"]]
        + [[r.code, r.title, r.category, str(r.likelihood), str(r.impact), str(r.inherent_score), str(r.residual_score), r.status] for r in risks],
        "Controls": [["Code", "Title", "Implementation Status", "Effectiveness"]]
        + [[c.control_code, c.title, c.implementation_status, c.effectiveness] for c in controls],
        "Audit Findings": [["ID", "Title", "Severity", "Status"]]
        + [[str(f.id), f.title, f.severity, f.status] for f in findings],
        "Remediations": [["ID", "Title", "Priority", "Due Date", "Status", "Auditor Verified"]]
        + [[str(rm.id), rm.title, rm.priority, rm.due_date, rm.status, str(rm.verified_by_auditor)] for rm in remediations],
    }

    try:
        import openpyxl  # type: ignore

        wb = openpyxl.Workbook()
        first = True
        for sheet_name, rows in sheets.items():
            ws = wb.active if first else wb.create_sheet(title=sheet_name[:31])
            ws.title = sheet_name[:31]
            first = False
            for row in rows:
                ws.append(row)
        out = io.BytesIO()
        wb.save(out)
        return out.getvalue()
    except ImportError:
        return _minimal_xlsx_fallback(sheets)
