# -*- coding: utf-8 -*-
"""Shared style kit for SOJIP curriculum PDFs. Import and call build_styles()."""
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
import os
import re

from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle,
    ListFlowable, ListItem, HRFlowable, KeepTogether, CondPageBreak
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER

TERRACOTTA = colors.HexColor("#C1592A")
SLATE = colors.HexColor("#334155")
SLATE_LIGHT = colors.HexColor("#64748B")
BG_LIGHT = colors.HexColor("#F8F5F2")
CODE_BG = colors.HexColor("#1E293B")
CODE_FG = colors.HexColor("#E2E8F0")


def build_styles():
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="CoverTitle", fontName="Helvetica-Bold", fontSize=28,
        textColor=TERRACOTTA, alignment=TA_CENTER, spaceAfter=14, leading=34,
    ))
    styles.add(ParagraphStyle(
        name="CoverSubtitle", fontName="Helvetica", fontSize=14,
        textColor=SLATE, alignment=TA_CENTER, spaceAfter=8, leading=19,
    ))
    styles.add(ParagraphStyle(
        name="CoverMeta", fontName="Helvetica", fontSize=10,
        textColor=SLATE_LIGHT, alignment=TA_CENTER, spaceAfter=4,
    ))
    styles.add(ParagraphStyle(
        name="LevelBanner", fontName="Helvetica-Bold", fontSize=16,
        textColor=colors.white, alignment=TA_LEFT, spaceAfter=0, leading=20,
    ))
    styles.add(ParagraphStyle(
        name="H1", keepWithNext=1, fontName="Helvetica-Bold", fontSize=18,
        textColor=TERRACOTTA, spaceBefore=4, spaceAfter=12, leading=22,
    ))
    styles.add(ParagraphStyle(
        name="H2", keepWithNext=1, fontName="Helvetica-Bold", fontSize=13.5,
        textColor=SLATE, spaceBefore=14, spaceAfter=7, leading=16,
    ))
    styles.add(ParagraphStyle(
        name="H3", keepWithNext=1, fontName="Helvetica-Bold", fontSize=11,
        textColor=SLATE, spaceBefore=9, spaceAfter=5, leading=13,
    ))
    styles.add(ParagraphStyle(
        name="Body", fontName="Helvetica", fontSize=10.2,
        textColor=SLATE, spaceAfter=7, leading=14.5, alignment=TA_LEFT,
    ))
    styles.add(ParagraphStyle(
        name="BodyItalic", parent=styles["Body"], fontName="Helvetica-Oblique",
        textColor=SLATE_LIGHT,
    ))
    styles.add(ParagraphStyle(
        name="CodeLabel", fontName="Helvetica-Oblique", fontSize=8, textColor=SLATE_LIGHT,
        spaceAfter=11, leading=10, keepWithNext=1,
    ))
    styles.add(ParagraphStyle(
        name="GuideLevel", fontName="Helvetica-Bold", fontSize=9.5, textColor=colors.white, leading=12,
    ))
    styles.add(ParagraphStyle(
        name="SojipBullet", parent=styles["Body"], leftIndent=14, spaceAfter=3,
    ))
    styles.add(ParagraphStyle(
        name="SojipCode", fontName="Courier", fontSize=8.6, textColor=CODE_FG,
        backColor=CODE_BG, leading=12, spaceAfter=25, spaceBefore=12,
        leftIndent=8, borderPadding=8, borderRadius=3,
    ))
    styles.add(ParagraphStyle(
        name="Callout", parent=styles["Body"], backColor=colors.HexColor("#FDF1EC"),
        borderPadding=8, borderColor=TERRACOTTA, borderWidth=0.75,
        leftIndent=6, rightIndent=6, spaceBefore=25, spaceAfter=25,
    ))
    styles.add(ParagraphStyle(
        name="Exercise", parent=styles["Body"], backColor=colors.HexColor("#EEF2F6"),
        borderPadding=8, borderColor=SLATE_LIGHT, borderWidth=0.5,
        leftIndent=6, rightIndent=6, spaceBefore=25, spaceAfter=25,
    ))
    styles.add(ParagraphStyle(
        name="TableHead", fontName="Helvetica-Bold", fontSize=9.3, textColor=colors.white,
    ))
    styles.add(ParagraphStyle(
        name="TableCell", fontName="Helvetica", fontSize=9, textColor=SLATE, leading=12,
    ))
    return styles


LEVEL_COLORS = {
    "Basics": colors.HexColor("#5B8266"),
    "Intermediate": colors.HexColor("#C1592A"),
    "Advanced": colors.HexColor("#4A5578"),
}


# Widest code line (in characters) that fits the frame in Courier 8.6pt:
# (6.7in frame - 8pt indent - 2x8pt padding) / (0.6 * 8.6pt) is about 88; 84 leaves margin.
CODE_MAX_COLS = 84

DEFAULT_OUT_DIR = os.environ.get(
    "SOJIP_PDF_OUT",
    os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                  "..", "..", "backend", "static", "resources")),
)


def pdf_path(slug):
    """Where a resource PDF belongs: <out dir>/<slug>.pdf (the filename the Resource card links to)."""
    return os.path.join(DEFAULT_OUT_DIR, f"{slug}.pdf")


def wrap_code(text, max_cols=CODE_MAX_COLS):
    """
    Wrap lines wider than the code frame at a space, indenting the continuation.
    The old renderer turned every space into a non-breaking space, so one long line
    was a single unbreakable 'word' that got chopped mid-token ('elapse' / 's').
    Returns (wrapped_text, [original lines that had to be wrapped]).
    """
    out, wrapped = [], []
    for line in text.split("\n"):
        if len(line) <= max_cols:
            out.append(line)
            continue
        wrapped.append(line)
        indent = len(line) - len(line.lstrip(" "))
        cont = " " * (indent + 4)
        rest = line
        first = True
        while len(rest) > max_cols:
            window = rest[:max_cols]
            cut = window.rfind(" ", (indent if first else len(cont)) + 12)
            if cut == -1:
                cut = max_cols
            out.append(rest[:cut].rstrip())
            rest = cont + rest[cut:].lstrip()
            first = False
        out.append(rest)
    return "\n".join(out), wrapped


class DocBuilder:
    """Small helper wrapping story-building so each PDF script stays short."""

    def __init__(self):
        self.styles = build_styles()
        self.story = []
        self._cover_slot = None
        self._pending = []         # headings/banners waiting to be glued to the next block
        self._levels = []          # (level, tagline), listed on the cover as "In this guide"
        self.wrapped_lines = []    # code lines that had to be wrapped (authors should shorten them)

    # -- cover ------------------------------------------------------------------
    def cover(self, title, subtitle, meta_lines):
        s = self.styles
        self.story.append(Spacer(1, 1.35 * inch))
        self.story.append(Paragraph(title, s["CoverTitle"]))
        self.story.append(Paragraph(subtitle, s["CoverSubtitle"]))
        self.story.append(Spacer(1, 0.3 * inch))
        for line in meta_lines:
            self.story.append(Paragraph(line, s["CoverMeta"]))
        self.story.append(Spacer(1, 0.45 * inch))
        self._cover_slot = len(self.story)   # "In this guide" is filled in at build time
        self.story.append(PageBreak())

    def _guide_table(self):
        if not self._levels:
            return []
        rows = []
        for level, tagline in self._levels:
            rows.append([Paragraph(level.upper(), self.styles["GuideLevel"]),
                         Paragraph(tagline, self.styles["TableCell"])])
        t = Table(rows, colWidths=[1.35 * inch, 5.15 * inch])
        style = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                 ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                 ("LEFTPADDING", (0, 0), (-1, -1), 10),
                 ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0"))]
        for r, (level, _) in enumerate(self._levels):
            style.append(("BACKGROUND", (0, r), (0, r), LEVEL_COLORS.get(level, TERRACOTTA)))
        t.setStyle(TableStyle(style))
        head = Paragraph("In this guide", self.styles["H3"])
        return [head, Spacer(1, 4), t]

    # -- structure -------------------------------------------------------------------
    # Headings never go straight onto the story. They wait in self._pending and are glued
    # to whatever comes next in ONE KeepTogether, so a heading can't be stranded at the foot
    # of a page. (ReportLab's own keepWithNext does not bind reliably to a KeepTogether
    # neighbour, which is what a short code block is, so we do the grouping ourselves.)
    def _emit(self, flowables, together=True):
        head, self._pending = self._pending, []
        if head and together:
            self.story.append(KeepTogether(head + flowables))
        elif head:
            # Long block that must be allowed to split (e.g. a 40-line listing): make sure the
            # heading starts with room for a few lines of it rather than at the very bottom.
            self.story.append(CondPageBreak(2.2 * inch))
            self.story.extend(head + flowables)
        elif together:
            self.story.append(KeepTogether(flowables))
        else:
            self.story.extend(flowables)

    def _flush(self):
        if self._pending:
            head, self._pending = self._pending, []
            self.story.extend(head)

    def level_banner(self, level, tagline):
        self._levels.append((level, tagline))
        color = LEVEL_COLORS.get(level, TERRACOTTA)
        t = Table([[Paragraph(f"{level.upper()}", self.styles["LevelBanner"])]], colWidths=[6.5 * inch])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), color),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ]))
        self._pending.extend([t, Spacer(1, 4), Paragraph(tagline, self.styles["BodyItalic"]), Spacer(1, 8)])

    def h1(self, text):
        self._pending.append(Paragraph(text, self.styles["H1"]))
        self._pending.append(HRFlowable(width="100%", thickness=1, color=TERRACOTTA, spaceAfter=10))

    def h2(self, text):
        self._pending.append(Paragraph(text, self.styles["H2"]))

    def h3(self, text):
        self._pending.append(Paragraph(text, self.styles["H3"]))

    def p(self, text):
        self._emit([Paragraph(text, self.styles["Body"])])

    def callout(self, text):
        self._emit([Paragraph(text, self.styles["Callout"])])

    def exercise(self, title, text):
        self._emit([Paragraph(f"<b>Practice: {title}</b><br/>{text}", self.styles["Exercise"])])

    def bullets(self, items):
        lst = ListFlowable(
            [ListItem(Paragraph(t, self.styles["SojipBullet"]), bulletColor=TERRACOTTA) for t in items],
            bulletType="bullet", start="circle", leftIndent=16,
        )
        self._emit([lst, Spacer(1, 6)], together=len(items) <= 6)

    def code(self, code_text, label=None):
        code_text, wrapped = wrap_code(code_text)
        self.wrapped_lines.extend(wrapped)
        escaped = (code_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
        escaped = escaped.replace("\n", "<br/>").replace(" ", "&nbsp;")
        parts = []
        if label:
            parts.append(Paragraph(label, self.styles["CodeLabel"]))
        parts.append(Paragraph(escaped, self.styles["SojipCode"]))
        # Short snippets stay whole on one page; long ones may flow across a break.
        self._emit(parts, together=code_text.count("\n") < 18)

    def table(self, headers, rows, col_widths):
        s = self.styles
        data = [[Paragraph(h, s["TableHead"]) for h in headers]] + \
               [[Paragraph(str(c), s["TableCell"]) for c in row] for row in rows]
        t = Table(data, colWidths=col_widths, repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), TERRACOTTA),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_LIGHT]),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ]))
        self._emit([t, Spacer(1, 12)], together=len(rows) <= 10)

    def page_break(self):
        """Start a new page only if little room is left. A forced break after every level
        left pages holding one paragraph; a banner now simply continues on the same page."""
        self._flush()
        self.story.append(CondPageBreak(3.4 * inch))

    def hard_break(self):
        self._flush()
        self.story.append(PageBreak())

    def spacer(self, h=10):
        (self._pending if self._pending else self.story).append(Spacer(1, h))

    # -- output -------------------------------------------------------------------------
    def build(self, path, title):
        self._flush()
        if self._cover_slot is not None:
            self.story[self._cover_slot:self._cover_slot] = self._guide_table()
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)

        def first_page(canvas, doc):
            w, h = letter
            canvas.saveState()
            canvas.setFillColor(TERRACOTTA)
            canvas.rect(0, h - 0.6 * inch, w, 0.6 * inch, stroke=0, fill=1)
            canvas.setFillColor(colors.white)
            canvas.setFont("Helvetica-Bold", 14)
            canvas.drawString(0.9 * inch, h - 0.38 * inch, "SOJIP")
            canvas.setFont("Helvetica", 9)
            canvas.drawRightString(w - 0.9 * inch, h - 0.37 * inch, "Technical Curriculum")
            canvas.setFillColor(SLATE_LIGHT)
            canvas.setFont("Helvetica", 8)
            canvas.drawCentredString(w / 2, 0.45 * inch, "sojip.com")
            canvas.restoreState()

        def later_pages(canvas, doc):
            w, h = letter
            canvas.saveState()
            canvas.setStrokeColor(colors.HexColor("#E2E8F0"))
            canvas.line(0.9 * inch, h - 0.6 * inch, w - 0.9 * inch, h - 0.6 * inch)
            canvas.line(0.9 * inch, 0.62 * inch, w - 0.9 * inch, 0.62 * inch)
            canvas.setFont("Helvetica-Bold", 8.5)
            canvas.setFillColor(TERRACOTTA)
            canvas.drawString(0.9 * inch, h - 0.5 * inch, "SOJIP")
            canvas.setFont("Helvetica", 8.5)
            canvas.setFillColor(SLATE_LIGHT)
            canvas.drawString(0.9 * inch + 34, h - 0.5 * inch, f"\u00b7  {title}")
            canvas.drawString(0.9 * inch, 0.45 * inch, "sojip.com")
            canvas.drawRightString(w - 0.9 * inch, 0.45 * inch, f"Page {doc.page}")
            canvas.restoreState()

        doc = SimpleDocTemplate(
            path, pagesize=letter,
            topMargin=0.85 * inch, bottomMargin=0.85 * inch,
            leftMargin=0.9 * inch, rightMargin=0.9 * inch,
            title=title, author="SOJIP", subject=f"{title} \u2014 SOJIP technical curriculum",
        )
        doc.build(self.story, onFirstPage=first_page, onLaterPages=later_pages)
        if self.wrapped_lines:
            print(f"  note: {len(self.wrapped_lines)} code line(s) were wider than {CODE_MAX_COLS} "
                  f"columns and got wrapped; consider shortening them:")
            for line in self.wrapped_lines[:4]:
                print("    " + line.strip()[:110])
