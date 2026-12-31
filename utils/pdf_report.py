"""Hospital-laboratory style PDF screening report (ReportLab).

Layout: branded header on every page, patient demographics, clinical history,
a results table (investigation / eye / result / unit / reference interval /
flag) grouped by department, interpretation, recommendations, methodology and
limitations, report status, and a footer with page numbers and a small
"AI generated" notice on every page.
"""

from __future__ import annotations

import io
import os
from datetime import datetime, timezone

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config.settings import APP_VERSION, DISCLAIMER, PRESCRIPTION_NOTICE, URGENT_CARE
from models.lab import FLAG_TEXT, lab_rows
from models.patient import risk_notes
from models.report import build_report, overall_summary

TEAL = colors.HexColor("#3A3F45")   # Graphite Silver report theme
TEAL_DARK = colors.HexColor("#2A2E33")
INK = colors.HexColor("#2A2E33")
MUTED = colors.HexColor("#6B7178")
LINE = colors.HexColor("#DADDE1")
SOFT = colors.HexColor("#F3F4F6")
FLAG_COLOURS = {"N": colors.HexColor("#2E9E6B"), "B": colors.HexColor("#B7791F"),
                "A": colors.HexColor("#C65353"), "I": colors.HexColor("#6C7770")}
LEVEL_HEX = {"ok": "#2E9E6B", "attention": "#B7791F", "prompt": "#C65353", "info": "#6C7770"}
LEVEL_TEXT = {"ok": "No concern flagged", "attention": "Review advised", "prompt": "Eye examination advised",
              "info": "Information"}

# --- fonts: a Unicode TTF if available (for ≤ ≥ °), else Helvetica --------------
_FONT, _FONT_BOLD, _UNICODE = "Helvetica", "Helvetica-Bold", False
for regular, bold in (
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
):
    if os.path.exists(regular) and os.path.exists(bold):
        try:
            pdfmetrics.registerFont(TTFont("ENSans", regular))
            pdfmetrics.registerFont(TTFont("ENSans-Bold", bold))
            pdfmetrics.registerFontFamily("ENSans", normal="ENSans", bold="ENSans-Bold", italic="ENSans",
                                          boldItalic="ENSans-Bold")
            _FONT, _FONT_BOLD, _UNICODE = "ENSans", "ENSans-Bold", True
        except Exception:  # pragma: no cover - fall back to Helvetica
            pass
        break


def _t(text) -> str:
    """Escape for Paragraph markup; replace glyphs Helvetica lacks."""
    s = "" if text is None else str(text)
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    if not _UNICODE:
        s = s.replace("≤", "&lt;=").replace("≥", "&gt;=").replace("—", "-").replace("–", "-").replace("·", "-")
    return s


def _styles():
    base = dict(fontName=_FONT, textColor=INK, leading=12, fontSize=9)
    return {
        "body": ParagraphStyle("body", **base),
        "small": ParagraphStyle("small", **{**base, "fontSize": 7.5, "leading": 9.5, "textColor": MUTED}),
        "cell": ParagraphStyle("cell", **{**base, "fontSize": 8.2, "leading": 10}),
        "cellb": ParagraphStyle("cellb", **{**base, "fontName": _FONT_BOLD, "fontSize": 8.2, "leading": 10}),
        "h1": ParagraphStyle("h1", **{**base, "fontName": _FONT_BOLD, "fontSize": 13, "leading": 16,
                                      "textColor": TEAL_DARK, "spaceBefore": 4, "spaceAfter": 4}),
        "h2": ParagraphStyle("h2", **{**base, "fontName": _FONT_BOLD, "fontSize": 10, "leading": 13,
                                      "textColor": colors.white}),
        "label": ParagraphStyle("label", **{**base, "fontSize": 7.2, "leading": 9, "textColor": MUTED}),
        "value": ParagraphStyle("value", **{**base, "fontName": _FONT_BOLD, "fontSize": 9}),
        "center": ParagraphStyle("center", **{**base, "alignment": TA_CENTER, "fontSize": 8, "textColor": MUTED}),
    }


def _section_bar(title: str, st: dict) -> Table:
    t = Table([[Paragraph(_t(title.upper()), st["h2"])]], colWidths=[180 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TEAL), ("LEFTPADDING", (0, 0), (-1, -1), 6),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return t


class _NumberedCanvas(rl_canvas.Canvas):
    """Canvas that knows the total page count (for 'Page x of y')."""

    def __init__(self, *args, meta: dict, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved = []
        self._meta = meta

    def showPage(self):  # noqa: N802 - ReportLab API
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved)
        for state in self._saved:
            self.__dict__.update(state)
            self._decorate(total)
            super().showPage()
        super().save()

    def _decorate(self, total: int) -> None:
        w, h = A4
        m = self._meta
        # Header band
        self.setFillColor(TEAL_DARK)
        self.rect(0, h - 26 * mm, w, 26 * mm, stroke=0, fill=1)
        self.setFillColor(TEAL)
        self.rect(0, h - 27.5 * mm, w, 1.5 * mm, stroke=0, fill=1)
        # Logo mark
        x0, y0 = 15 * mm, h - 21 * mm
        self.setFillColor(colors.white)
        self.roundRect(x0, y0, 15 * mm, 15 * mm, 3.5 * mm, stroke=0, fill=1)
        self.setStrokeColor(TEAL_DARK)
        self.setLineWidth(1.6)
        p = self.beginPath()
        cx, cy = x0 + 7.5 * mm, y0 + 7.5 * mm
        p.moveTo(cx - 5.5 * mm, cy)
        p.curveTo(cx - 3 * mm, cy + 4 * mm, cx + 3 * mm, cy + 4 * mm, cx + 5.5 * mm, cy)
        p.curveTo(cx + 3 * mm, cy - 4 * mm, cx - 3 * mm, cy - 4 * mm, cx - 5.5 * mm, cy)
        self.drawPath(p, stroke=1, fill=0)
        self.setFillColor(TEAL_DARK)
        self.circle(cx, cy, 1.9 * mm, stroke=0, fill=1)
        # Titles
        self.setFillColor(colors.white)
        self.setFont(_FONT_BOLD, 15)
        self.drawString(34 * mm, h - 12.5 * mm, "EyeNova AI")
        self.setFont(_FONT, 8.5)
        self.drawString(34 * mm, h - 17.5 * mm, "Digital Vision Screening Centre  ·  Department of Ophthalmic Screening"
                        if _UNICODE else "Digital Vision Screening Centre - Department of Ophthalmic Screening")
        self.setFont(_FONT_BOLD, 11)
        self.drawRightString(w - 15 * mm, h - 12.5 * mm, "VISION SCREENING REPORT")
        self.setFont(_FONT, 8)
        self.drawRightString(w - 15 * mm, h - 17.5 * mm, f"Report No: {m['report_no']}")
        self.drawRightString(w - 15 * mm, h - 21.5 * mm, f"Patient ID: {m['patient_id']}")
        # Footer
        self.setStrokeColor(LINE)
        self.setLineWidth(0.6)
        self.line(15 * mm, 16 * mm, w - 15 * mm, 16 * mm)
        self.setFillColor(MUTED)
        self.setFont(_FONT, 7)
        self.drawString(15 * mm, 12 * mm, f"{m['patient_name']}  |  Generated {m['generated']}  |  EyeNova AI v{APP_VERSION}")
        self.drawRightString(w - 15 * mm, 12 * mm, f"Page {self._pageNumber} of {total}")
        self.setFont(_FONT, 5.8)
        self.setFillColor(colors.HexColor("#8E9A98"))
        self.drawCentredString(w / 2, 7 * mm, "AI generated")


def build_pdf(payload: dict, calibration: dict | None = None) -> bytes:
    """Render the screening session ``payload`` (from utils.state.session_payload) to PDF bytes."""
    st = _styles()
    results = dict(payload.get("results") or {})
    patient = results.pop("patient", None) or {}
    created = payload.get("created_at") or datetime.now(timezone.utc).isoformat(timespec="seconds")
    created_dt = datetime.fromisoformat(created)
    report_no = f"ENR-{created_dt:%Y%m%d}-{str(payload.get('id', '000000'))[:6].upper()}"
    meta = {
        "report_no": report_no,
        "patient_id": patient.get("patient_id", "Not registered"),
        "patient_name": patient.get("full_name") or "Patient name not provided",
        "generated": f"{created_dt:%d %b %Y %H:%M} UTC",
    }

    from models.reliability import assess

    rel = assess(payload)
    story: list = []
    # --- Patient details ---------------------------------------------------------
    age = patient.get("age")
    dob = patient.get("date_of_birth")
    fields = [
        ("Patient name", meta["patient_name"]), ("Patient ID", meta["patient_id"]),
        ("Age / Sex", f"{age if age is not None else '—'} yrs / {patient.get('sex', '—')}"),
        ("Date of birth", datetime.fromisoformat(dob).strftime("%d %b %Y") if dob else "—"),
        ("Report number", report_no), ("Screening date", f"{created_dt:%d %b %Y}"),
        ("Report generated", meta["generated"]), ("Referred by", "Self-referred (online screening)"),
        ("Current correction", patient.get("correction", "—")), ("Last eye examination", patient.get("last_exam", "—")),
        ("Screen calibration", (f"{calibration['px_per_mm']:.3f} px/mm" + (" (approximate)" if calibration.get("approximate") else " (bank card)"))
         if calibration else "Not recorded"),
        ("Daily screen time", f"{patient.get('screen_hours', '—')} h" if patient else "—"),
        ("Result reliability", f"{rel['level']} (test-quality index {rel['index']}/100)"),
        ("Report type", "Screening — not diagnostic"),
    ]
    cells = [[Paragraph(_t(lbl), st["label"]), Paragraph(_t(val), st["value"])] for lbl, val in fields]
    if len(cells) % 2:
        cells.append([Paragraph("", st["label"]), Paragraph("", st["value"])])
    grid = [cells[i] + cells[i + 1] for i in range(0, len(cells), 2)]
    t = Table(grid, colWidths=[30 * mm, 60 * mm, 30 * mm, 60 * mm])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.3, LINE),
                           ("BACKGROUND", (0, 0), (0, -1), SOFT), ("BACKGROUND", (2, 0), (2, -1), SOFT),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 3),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    story += [Spacer(1, 2 * mm), _section_bar("Patient details", st), Spacer(1, 1.5 * mm), t, Spacer(1, 4 * mm)]

    # --- Clinical history ---------------------------------------------------------------
    hist = [
        ("Presenting symptoms", ", ".join(patient.get("symptoms") or []) or "None reported"),
        ("Ocular history", ", ".join(patient.get("ocular_history") or []) or "None reported"),
        ("Medical history", ", ".join(patient.get("medical_history") or []) or "None reported"),
        ("Family history", ", ".join(patient.get("family_history") or []) or "None reported"),
        ("Medications", patient.get("medications") or "None reported"),
    ]
    if patient.get("notes"):
        hist.append(("Patient notes", patient["notes"]))
    if not patient:
        hist = [("Clinical history", "Patient intake was not completed.")]
    ht = Table([[Paragraph(_t(a), st["label"]), Paragraph(_t(b), st["cell"])] for a, b in hist],
               colWidths=[38 * mm, 142 * mm])
    ht.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]))
    story += [_section_bar("Clinical history", st), Spacer(1, 1.5 * mm), ht, Spacer(1, 4 * mm)]

    # --- Results table ---------------------------------------------------------------------
    rows = lab_rows(results)
    story.append(_section_bar("Investigation results", st))
    story.append(Spacer(1, 1.5 * mm))
    if rows:
        head = ["Investigation", "Eye", "Result", "Unit", "Reference interval", "Flag"]
        data = [[Paragraph(_t(h), st["cellb"]) for h in head]]
        style = [("BACKGROUND", (0, 0), (-1, 0), SOFT), ("LINEBELOW", (0, 0), (-1, 0), 0.8, TEAL),
                 ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                 ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5)]
        dept = None
        for r in rows:
            if r["department"] != dept:
                dept = r["department"]
                data.append([Paragraph(f"<b>{_t(dept)}</b>", ParagraphStyle("d", parent=st["cell"], textColor=TEAL_DARK)),
                             "", "", "", "", ""])
                style.append(("SPAN", (0, len(data) - 1), (-1, len(data) - 1)))
                style.append(("LINEBELOW", (0, len(data) - 1), (-1, len(data) - 1), 0.3, LINE))
            fc = FLAG_COLOURS[r["flag"]]
            flag_style = ParagraphStyle("f", parent=st["cellb"], textColor=fc)
            result_style = st["cellb"] if r["flag"] == "A" else st["cell"]
            data.append([Paragraph(_t(r["test"]), st["cell"]), Paragraph(_t(r["eye"]), st["cell"]),
                         Paragraph(_t(r["result"]), result_style), Paragraph(_t(r["unit"]), st["cell"]),
                         Paragraph(_t(r["reference"]), st["cell"]),
                         Paragraph(_t(FLAG_TEXT[r["flag"]]), flag_style)])
            style.append(("LINEBELOW", (0, len(data) - 1), (-1, len(data) - 1), 0.2, LINE))
        rt = Table(data, colWidths=[58 * mm, 17 * mm, 40 * mm, 15 * mm, 30 * mm, 20 * mm], repeatRows=1)
        rt.setStyle(TableStyle(style))
        story.append(rt)
        story.append(Spacer(1, 1 * mm))
        story.append(Paragraph(_t("Flags: Normal = within typical screening range; Borderline = slightly outside; "
                                  "Abnormal = outside range, review advised; Inconclusive = test could not be interpreted. "
                                  "Reference intervals are typical adult screening values."), st["small"]))
    else:
        story.append(Paragraph("No screening tests were completed in this session.", st["body"]))
    story.append(Spacer(1, 4 * mm))

    # --- Interpretation --------------------------------------------------------------------------
    sections = build_report(results)
    level, summary = overall_summary(sections)
    if sections:
        header = [_section_bar("Interpretation", st), Spacer(1, 1.5 * mm)]
        for sec in sections:
            block = [
                Paragraph(f"<b>{_t(sec['title'])}</b>  <font color='{LEVEL_HEX[sec['level']]}'>"
                          f"[{_t(LEVEL_TEXT[sec['level']])}]</font>", st["body"]),
                Paragraph(_t(sec["result"]), st["cell"]),
                Paragraph(f"<i>Recommendation:</i> {_t(sec['next_step'])}", st["cell"]),
                Spacer(1, 2.5 * mm),
            ]
            story.append(KeepTogether(header + block))
            header = []

    # --- Recommendations ------------------------------------------------------------------------------
    rec = [Paragraph(f"<b>Overall screening impression:</b> {_t(summary)}", st["body"])]
    for n in risk_notes(patient):
        rec.append(Paragraph("• " + _t(n), st["cell"]))
    rec.append(Spacer(1, 1.5 * mm))
    rec.append(Paragraph(f"<b>Urgent care:</b> {_t(URGENT_CARE)}", st["cell"]))
    box = Table([[rec]], colWidths=[180 * mm])
    box.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.8, TEAL), ("BACKGROUND", (0, 0), (-1, -1), SOFT),
                             ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                             ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    story += [KeepTogether([_section_bar("Recommendations", st), Spacer(1, 1.5 * mm), box]), Spacer(1, 4 * mm)]

    # --- AI analysis -------------------------------------------------------------------------------------------
    ai_lines = []
    for key, r in ((payload.get("results") or {}).get("visual_acuity") or {}).items():
        if r and r.get("ci95"):
            ai_lines.append(f"Bayesian adaptive acuity (QUEST+), {key.replace('_', ' ')}: {r['logmar']:+.2f} logMAR, "
                            f"95% credible range {r['ci95'][0]:+.2f} to {r['ci95'][1]:+.2f} ({r['presented']} letters).")
    sym = (patient or {}).get("symptom_ai") or {}
    if sym:
        ai_lines.append("Clinical NLP of symptom text: found " + (", ".join(sym.get("present") or []) or "none")
                        + ("; ruled out " + ", ".join(sym["negated"]) if sym.get("negated") else "")
                        + f"; triage {sym.get('triage', 'none').upper()}.")
    try:
        from ai.dataset_models import describe, refraction_from_session

        eyes = refraction_from_session(results, patient)["eyes"]
        ai_lines += ["Refraction models trained on NHANES survey data (estimate, not a prescription). " + describe(e, p)
                     for e, p in eyes.items()]
    except Exception:  # noqa: BLE001 - the report must still print without the trained models
        pass
    try:
        from ai import referral_model

        bundle = referral_model.load()
        if bundle and (payload.get("results") or {}):
            pred = referral_model.predict(bundle, payload)
            card = bundle["card"]
            ai_lines.append(f"Machine-learning referral model ({card['algorithm']}, trained on {card['data']['cases']} "
                            f"clinician-labelled cases, CV ROC-AUC {card['cv_results'][card['algorithm']]['roc_auc']:.2f}): "
                            f"referral probability {pred['probability'] * 100:.0f}% ({pred['band']}).")
    except Exception:  # noqa: BLE001 - the report must still print if the model file is unreadable
        pass
    if ai_lines:
        story += [KeepTogether([_section_bar("AI analysis (decision support)", st), Spacer(1, 1.5 * mm)]
                               + [Paragraph("• " + _t(x), st["cell"]) for x in ai_lines]), Spacer(1, 4 * mm)]

    # --- Methodology & status ------------------------------------------------------------------------------
    method = (
        "Distance acuity: logMAR Tumbling-E chart, ETDRS layout and letter-by-letter scoring (ISO 8596). "
        "Near acuity: N-notation reading passages at 40 cm. Colour vision: original pseudoisochromatic plates on "
        "dichromat confusion lines (Machado 2009). Amsler grid: 20° central field. Astigmatism: clock-dial chart. "
        "Contrast: Pelli-Robson triplet method with gamma-corrected 8-bit contrast. Glasses number: blur model from "
        "unaided acuity cross-checked with the measured clear point (estimate only). Stimulus sizes derived from "
        "bank-card screen calibration."
    )
    story += [
        KeepTogether([
            _section_bar("Methodology, limitations and report status", st), Spacer(1, 1.5 * mm),
            Paragraph(_t(method), st["cell"]), Spacer(1, 1.5 * mm),
            Paragraph(f"<b>Prescription:</b> {_t(PRESCRIPTION_NOTICE)}", st["cell"]), Spacer(1, 1.5 * mm),
            Paragraph(f"<b>Disclaimer:</b> {_t(DISCLAIMER)}", st["cell"]), Spacer(1, 1.5 * mm),
            Paragraph("<b>Test quality:</b> " + _t("; ".join(rel["issues"]) or "No quality issues detected."),
                      st["cell"]), Spacer(1, 1.5 * mm),
            Paragraph("<b>Report status:</b> Automated screening report. Not reviewed or signed by a clinician; "
                      "this document is not a medical diagnosis or prescription.", st["cell"]),
        ]),
        Spacer(1, 6 * mm),
        Paragraph("*** End of report ***", st["center"]),
    ]

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=33 * mm,
                            bottomMargin=22 * mm, title=f"EyeNova AI screening report {report_no}",
                            author="EyeNova AI (automated)", subject="Vision screening report")
    doc.build(story, canvasmaker=lambda *a, **k: _NumberedCanvas(*a, meta=meta, **k))
    return buf.getvalue()
