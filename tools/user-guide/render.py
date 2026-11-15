# -*- coding: utf-8 -*-
"""Builds sojip.pdf — the comprehensive SOJIP user guide."""
import os
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Table,
    TableStyle, Image, HRFlowable, PageBreak, KeepTogether, ListFlowable, ListItem,
)
from reportlab.pdfgen import canvas as pdfcanvas

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
DIAG = os.path.join(_HERE, "diagrams")
OUT = os.path.join(
    os.environ.get("SOJIP_PDF_OUT", os.path.normpath(os.path.join(_HERE, "..", "..", "backend", "static", "resources"))),
    "how-to-use-sojip.pdf",
)

# ---- palette ----
TERRACOTTA = colors.HexColor("#c2673d")
TERRACOTTA_DARK = colors.HexColor("#8a4525")
TERRACOTTA_LIGHT = colors.HexColor("#f7e6da")
SLATE_900 = colors.HexColor("#0f172a")
SLATE_700 = colors.HexColor("#334155")
SLATE_500 = colors.HexColor("#64748b")
SLATE_300 = colors.HexColor("#cbd5e1")
SLATE_100 = colors.HexColor("#f1f5f9")
EMERALD = colors.HexColor("#059669")
EMERALD_BG = colors.HexColor("#dcfce7")
AMBER = colors.HexColor("#d97706")
AMBER_BG = colors.HexColor("#fef3c7")
RED = colors.HexColor("#dc2626")
RED_BG = colors.HexColor("#fee2e2")

LEVEL_COLORS = {
    "BEGINNER": (TERRACOTTA_LIGHT, TERRACOTTA_DARK),
    "INTERMEDIATE": (colors.HexColor("#fde68a"), colors.HexColor("#92400e")),
    "ADVANCED": (colors.HexColor("#bbf7d0"), colors.HexColor("#166534")),
    "PROFESSIONAL": (colors.HexColor("#bfdbfe"), colors.HexColor("#1e3a8a")),
    "EXPERT": (colors.HexColor("#e9d5ff"), colors.HexColor("#581c87")),
}

PAGE_W, PAGE_H = LETTER


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


S_TITLE = ParagraphStyle("Title", fontName="Helvetica-Bold", fontSize=30, leading=36,
                          textColor=SLATE_900, alignment=TA_CENTER, spaceAfter=6)
S_SUBTITLE = ParagraphStyle("Subtitle", fontName="Helvetica", fontSize=14, leading=20,
                             textColor=TERRACOTTA_DARK, alignment=TA_CENTER, spaceAfter=4)
S_COVER_META = ParagraphStyle("CoverMeta", fontName="Helvetica", fontSize=10.5, leading=15,
                               textColor=SLATE_500, alignment=TA_CENTER)

S_H1 = ParagraphStyle("H1", fontName="Helvetica-Bold", fontSize=20, leading=25,
                       textColor=colors.white, spaceBefore=0, spaceAfter=0)
S_H2 = ParagraphStyle("H2", fontName="Helvetica-Bold", fontSize=15, leading=19,
                       textColor=TERRACOTTA_DARK, spaceBefore=16, spaceAfter=8, keepWithNext=1)
S_H3 = ParagraphStyle("H3", fontName="Helvetica-Bold", fontSize=12, leading=16,
                       textColor=SLATE_900, spaceBefore=12, spaceAfter=5, keepWithNext=1)
S_BODY = ParagraphStyle("Body", fontName="Helvetica", fontSize=10, leading=14.5,
                         textColor=SLATE_900, spaceAfter=7, alignment=TA_LEFT)
S_BODY_TIGHT = ParagraphStyle("BodyTight", parent=S_BODY, spaceAfter=2)
S_ITALIC = ParagraphStyle("Italic", parent=S_BODY, fontName="Helvetica-Oblique",
                           textColor=SLATE_700)
S_BULLET = ParagraphStyle("Bullet", parent=S_BODY, spaceAfter=4)
S_CAPTION = ParagraphStyle("Caption", fontName="Helvetica-Oblique", fontSize=8.7,
                            leading=11.5, textColor=SLATE_500, alignment=TA_CENTER,
                            spaceBefore=4, spaceAfter=12)
S_TOC = ParagraphStyle("Toc", fontName="Helvetica", fontSize=11, leading=20,
                        textColor=SLATE_900)
S_TOC_NUM = ParagraphStyle("TocNum", fontName="Helvetica-Bold", fontSize=11, leading=20,
                            textColor=TERRACOTTA_DARK)
S_LEVEL_HEAD = ParagraphStyle("LevelHead", fontName="Helvetica-Bold", fontSize=13,
                               leading=17, spaceAfter=6)
S_LEVEL_BODY = ParagraphStyle("LevelBody", fontName="Helvetica", fontSize=9.6,
                               leading=13.8, spaceAfter=5)
S_CARD_TITLE = ParagraphStyle("CardTitle", fontName="Helvetica-Bold", fontSize=11,
                               leading=14, textColor=SLATE_900, spaceAfter=3)
S_CARD_BODY = ParagraphStyle("CardBody", fontName="Helvetica", fontSize=9.3,
                              leading=13, textColor=SLATE_700, spaceAfter=2)


def bullets(items, style_=S_BULLET, bullet_color=TERRACOTTA):
    flow = []
    for it in items:
        flow.append(ListItem(Paragraph(it, style_), bulletColor=bullet_color,
                              value="\u2022", leftIndent=14))
    return ListFlowable(flow, bulletType="bullet", start="\u2022", leftIndent=8, spaceBefore=2, spaceAfter=8)


def image_block(name, width=6.3 * inch, caption=None):
    path = f"{DIAG}/{name}.png"
    from PIL import Image as PILImage
    with PILImage.open(path) as im:
        w, h = im.size
    ratio = h / w
    img = Image(path, width=width, height=width * ratio)
    flow = [img]
    if caption:
        flow.append(Paragraph(caption, S_CAPTION))
    return KeepTogether(flow)


def image_pair(name_a, name_b, width_each=3.05 * inch, caption=None):
    """Two screenshots side by side (e.g. before/after)."""
    from PIL import Image as PILImage
    cells = []
    for name in (name_a, name_b):
        path = f"{DIAG}/{name}.png"
        with PILImage.open(path) as im:
            w, h = im.size
        cells.append(Image(path, width=width_each, height=width_each * h / w))
    t = Table([cells], colWidths=[3.15 * inch, 3.15 * inch])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    flow = [t]
    if caption:
        flow.append(Paragraph(caption, S_CAPTION))
    return KeepTogether(flow)


def section_banner(title, subtitle=None):
    """Full-width terracotta banner used to open each major section."""
    inner = [Paragraph(title, S_H1)]
    if subtitle:
        inner.append(Paragraph(subtitle,
                                ParagraphStyle("BannerSub", fontName="Helvetica", fontSize=10.5,
                                               leading=14, textColor=colors.white, spaceBefore=4)))
    t = Table([[inner]], colWidths=[6.3 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), TERRACOTTA),
        ("LEFTPADDING", (0, 0), (-1, -1), 18),
        ("RIGHTPADDING", (0, 0), (-1, -1), 18),
        ("TOPPADDING", (0, 0), (-1, -1), 14),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 14),
    ]))
    return [t, Spacer(1, 14)]


def callout(title, body, bg, border, text_color=SLATE_900, icon=""):
    p_title = Paragraph(f"<b>{icon + ' ' if icon else ''}{title}</b>", ParagraphStyle(
        "CalloutTitle", fontName="Helvetica-Bold", fontSize=10.3, leading=13.5, textColor=text_color))
    p_body = Paragraph(body, ParagraphStyle(
        "CalloutBody", fontName="Helvetica", fontSize=9.5, leading=13.2, textColor=text_color, spaceBefore=3))
    t = Table([[[p_title, p_body]]], colWidths=[6.3 * inch])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("BOX", (0, 0), (-1, -1), 1.1, border),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    return [t, Spacer(1, 10)]


def phase_card(number, name, tagline, purpose, artifact, how_to, pitfalls, color):
    rows = []
    header = Table(
        [[Paragraph(f'<b>PHASE {number}</b>', ParagraphStyle(
            "PN", fontName="Helvetica-Bold", fontSize=9, textColor=colors.white)),
          Paragraph(f'<b>{name}</b>', ParagraphStyle(
              "PName", fontName="Helvetica-Bold", fontSize=14, textColor=colors.white))]],
        colWidths=[1.0 * inch, 5.3 * inch],
    )
    header.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), color),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (0, 0), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    rows.append(header)
    rows.append(Paragraph(tagline, S_ITALIC))
    rows.append(Paragraph("<b>Why it matters</b>", S_H3))
    rows.append(Paragraph(purpose, S_BODY))
    rows.append(Paragraph("<b>What you'll fill in</b>", S_H3))
    rows.append(Paragraph(artifact, S_BODY))
    rows.append(Paragraph("<b>How to succeed here</b>", S_H3))
    rows.append(bullets(how_to))
    rows.append(Paragraph("<b>Common pitfalls</b>", S_H3))
    rows.append(bullets(pitfalls, bullet_color=RED))
    return rows


def level_row(cells_content):
    t = Table([cells_content], colWidths=[1.26 * inch] * 5)
    style_cmds = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("BOX", (0, 0), (-1, -1), 0.6, SLATE_300),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, SLATE_300),
    ]
    t.setStyle(TableStyle(style_cmds))
    return t


# ------------------------------------------------------------------
# Page template: header/footer chrome
# ------------------------------------------------------------------
def draw_chrome(c: pdfcanvas.Canvas, doc):
    c.saveState()
    if doc.page > 1:
        c.setFillColor(SLATE_100)
        c.rect(0, PAGE_H - 0.55 * inch, PAGE_W, 0.55 * inch, stroke=0, fill=1)
        c.setFillColor(TERRACOTTA_DARK)
        c.setFont("Helvetica-Bold", 9.5)
        c.drawString(0.75 * inch, PAGE_H - 0.37 * inch, "SOJIP User Guide")
        c.setFillColor(SLATE_500)
        c.setFont("Helvetica", 9)
        c.drawRightString(PAGE_W - 0.75 * inch, PAGE_H - 0.37 * inch, doc._section_name)

        c.setStrokeColor(SLATE_300)
        c.setLineWidth(0.6)
        c.line(0.75 * inch, 0.6 * inch, PAGE_W - 0.75 * inch, 0.6 * inch)
        c.setFillColor(SLATE_500)
        c.setFont("Helvetica", 8.5)
        c.drawString(0.75 * inch, 0.42 * inch, "sojip.com")
        c.drawRightString(PAGE_W - 0.75 * inch, 0.42 * inch, f"Page {doc.page - 1}")
    c.restoreState()


class GuideDoc(BaseDocTemplate):
    def __init__(self, filename, **kw):
        # The embedded title is what a PDF viewer shows in its tab; it used to be "(anonymous)".
        kw.setdefault("title", "How to Use SOJIP")
        kw.setdefault("author", "SOJIP")
        kw.setdefault("subject", "A complete guide to the SOJIP platform, for students and teachers")
        super().__init__(filename, pagesize=LETTER, **kw)
        self._section_name = ""
        margin = 0.75 * inch
        frame_cover = Frame(margin, margin, PAGE_W - 2 * margin, PAGE_H - 2 * margin,
                             id="cover", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        frame_body = Frame(margin, 0.8 * inch, PAGE_W - 2 * margin, PAGE_H - 1.75 * inch,
                            id="body", leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
        self.addPageTemplates([
            PageTemplate(id="Cover", frames=[frame_cover], onPage=lambda c, d: None),
            PageTemplate(id="Body", frames=[frame_body], onPage=draw_chrome),
        ])

    def afterFlowable(self, flowable):
        # Track the current section name (for the running header) whenever
        # a SectionMarker flowable passes through the story.
        if isinstance(flowable, SectionMarker):
            self._section_name = flowable.name


from reportlab.platypus import Flowable, NextPageTemplate


class SectionMarker(Flowable):
    """Invisible flowable that updates the running-header section name."""

    def __init__(self, name):
        super().__init__()
        self.name = name
        self.width = 0
        self.height = 0

    def draw(self):
        pass


def set_section(flow_list, name):
    flow_list.append(SectionMarker(name))


# ======================================================================
# BUILD THE STORY
# ======================================================================
story = []

# ---------------- COVER ----------------
story.append(Spacer(1, 0.7 * inch))
logo_bar = Table([[""]], colWidths=[1.4 * inch], rowHeights=[0.12 * inch])
logo_bar.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TERRACOTTA)]))
story.append(logo_bar)
story.append(Spacer(1, 0.35 * inch))
story.append(Paragraph("SOJIP", ParagraphStyle("Wordmark", fontName="Helvetica-Bold", fontSize=44,
                                                leading=52, textColor=TERRACOTTA, alignment=TA_CENTER,
                                                spaceAfter=8)))
story.append(Paragraph("Seed &bull; Offspring &bull; Journey", ParagraphStyle(
    "WordmarkSub", fontName="Helvetica-Oblique", fontSize=11, textColor=SLATE_500,
    alignment=TA_CENTER, spaceAfter=40)))

story.append(Paragraph("The Complete Guide to Building Your Project on SOJIP", S_TITLE))
story.append(Paragraph("From First Idea to a Living, Maintained Product", S_SUBTITLE))
story.append(Spacer(1, 30))
story.append(image_block("01_pipeline", width=6.0 * inch))
story.append(Spacer(1, 30))
story.append(Paragraph(
    "For students &bull; teachers &bull; professionals<br/>"
    "Beginner through Expert &mdash; everyone starts on page one",
    S_COVER_META))
story.append(Spacer(1, 60))
story.append(HRFlowable(width="40%", thickness=1, color=SLATE_300, hAlign="CENTER"))
story.append(Spacer(1, 8))
story.append(Paragraph("sojip.com", ParagraphStyle(
    "CoverURL", fontName="Helvetica-Bold", fontSize=11, textColor=TERRACOTTA_DARK,
    alignment=TA_CENTER)))

story.append(NextPageTemplate("Body"))
story.append(PageBreak())

# ---------------- TABLE OF CONTENTS ----------------
set_section(story, "Contents")
story += section_banner("Contents")
toc_entries = [
    ("1", "Why SOJIP Exists"),
    ("2", "How the Platform Works: Phases, Gates, and the Workspace"),
    ("3", "Phase 1 \u2014 Idea"),
    ("4", "Phase 2 \u2014 Plan"),
    ("5", "Phase 3 \u2014 Blueprint"),
    ("6", "Phase 4 \u2014 Scaffold"),
    ("7", "Phase 5 \u2014 Development"),
    ("8", "Phase 6 \u2014 Deployment"),
    ("9", "Phase 7 \u2014 Maintenance"),
    ("10", "The UI Workspace"),
    ("11", "Getting the Most from the AI Mentor"),
    ("12", "Phase Rush: Quick Practice"),
    ("13", "The Resource Library and Code Library"),
    ("14", "Teacher Notes: For Teachers and For Students"),
    ("15", "Growing Through the Levels: Beginner to Expert"),
    ("16", "Quick Reference Card"),
    ("17", "Troubleshooting &amp; FAQ"),
]
toc_rows = []
for num, title in toc_entries:
    toc_rows.append([Paragraph(num, S_TOC_NUM), Paragraph(title, S_TOC)])
toc_table = Table(toc_rows, colWidths=[0.4 * inch, 5.9 * inch])
toc_table.setStyle(TableStyle([
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("LINEBELOW", (0, 0), (-1, -2), 0.4, SLATE_300),
    ("TOPPADDING", (0, 0), (-1, -1), 6),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
]))
story.append(toc_table)
story.append(PageBreak())

# ---------------- 1. WHY SOJIP EXISTS ----------------
set_section(story, "1. Why SOJIP Exists")
story += section_banner("1. Why SOJIP Exists", "What this platform is for, and why it's built this way")

story.append(Paragraph(
    "SOJIP takes a project from a rough idea to a real, maintained product, through seven "
    "phases: <b>Idea, Plan, Blueprint, Scaffold, Development, Deployment,</b> and "
    "<b>Maintenance</b>. Every phase produces something concrete you can point to, and every "
    "phase is checked before you move to the next one \u2014 by a mix of straightforward rules "
    "and an AI Mentor that reads your work and gives you real feedback.", S_BODY))

story.append(Paragraph(
    "The name comes from <b>S</b>eed, <b>O</b>ffspring, and <b>J</b>ourney, and it's a fair "
    "description of what happens here: your idea is the seed, the product you ship is the "
    "offspring, and the seven phases are the journey between them. Nobody skips steps and "
    "nobody ships something nobody ever thought through \u2014 the platform's whole design is "
    "built around making sure the thinking happens before the building does, and that the "
    "building actually happens once the thinking is done.", S_BODY))

story += callout(
    "Why this matters",
    "Most students (and plenty of professionals) either plan forever and never ship, or ship "
    "first and figure out what they were building along the way. SOJIP's phase-and-gate "
    "structure exists to prevent both failure modes: the Idea check pushes you to commit to "
    "something concrete instead of circling forever, and the Plan and Blueprint checks make "
    "sure you've really thought the work through before you start building it.",
    bg=TERRACOTTA_LIGHT, border=TERRACOTTA, text_color=TERRACOTTA_DARK)

story.append(Paragraph("Who this guide is for", S_H2))
story.append(Paragraph(
    "This guide has something for everyone who touches the platform:", S_BODY))
story.append(bullets([
    "Students working through their first project, who need to know exactly what each "
    "phase is asking for and how to get a gate to pass.",
    "Teachers who push Teacher Notes to their classes and want to know what students "
    "actually see, and how to time their guidance well.",
    "Professionals and mentors using SOJIP to structure a real project or to coach others "
    "through one, who want to use the platform's more advanced tools \u2014 GitHub integration, "
    "commit review, deployment tracking \u2014 to their full extent.",
]))
story.append(Paragraph(
    "Section 15 breaks all of this down further into five levels \u2014 Beginner, Intermediate, "
    "Advanced, Professional, and Expert \u2014 so however far along you are, you can find the "
    "guidance pitched at exactly where you're standing.", S_BODY))
story.append(PageBreak())

# ---------------- 2. HOW THE PLATFORM WORKS ----------------
set_section(story, "2. How the Platform Works")
story += section_banner("2. How the Platform Works", "Phases, gates, and the workspace you'll live in")

story.append(Paragraph("The seven phases", S_H2))
story.append(Paragraph(
    "Every project moves through the same seven phases, in the same order. You always know "
    "where you are and what's next.", S_BODY))
story.append(image_block("01_pipeline", width=6.3 * inch))

story.append(Paragraph("Gates: how the platform decides you're ready", S_H2))
story.append(Paragraph(
    "Between every phase sits a <b>gate</b>. A gate is not a single AI making a judgment call "
    "on a whim \u2014 it's two things working together:", S_BODY))
story.append(bullets([
    "<b>Deterministic checks</b> \u2014 plain rules: is the required field filled in, is your "
    "retrospective long enough to mean something, does your diagram have at least one node.",
    "<b>The AI Mentor</b> \u2014 reads what you've actually written and judges depth and "
    "quality, not just presence. It can ask a genuine follow-up question if something reads "
    "as thin, even when every field is technically filled in.",
]))
story.append(image_block("03_gate", width=6.3 * inch))
story += callout(
    "How a gate moves you on",
    "When you press the Advance button, the platform runs that phase's gate. If it passes, "
    "your project moves to the next phase and you land on its page. If it doesn't, you get a "
    "specific list of what's missing and nothing changes. The button sits on the page of the "
    "phase your project is currently on, and only the project's owner or a teacher sees it. "
    "Every phase page stays open to visit either way, so you can look ahead or go back and "
    "revise finished work.",
    bg=TERRACOTTA_LIGHT, border=TERRACOTTA, text_color=TERRACOTTA_DARK)
story += callout(
    "What if the AI Mentor is slow or unavailable?",
    "The AI Mentor's answer can take anywhere from a few seconds to a couple of minutes, "
    "depending on how busy it is. You don't have to sit and stare at a frozen screen \u2014 the "
    "waiting screen has a visible progress state and a Cancel button, and on several gates "
    "(the ones where the AI's role is just to add a helpful tip, not to decide pass/fail) "
    "your result appears immediately and the tip fills in quietly a moment later. If the AI "
    "genuinely can't be reached, most gates fall back to the deterministic checks alone "
    "rather than leaving you stuck.",
    bg=AMBER_BG, border=AMBER, text_color=colors.HexColor("#78350f"))

story.append(Paragraph("The Workspace: your home for every phase", S_H2))
story.append(Paragraph(
    "Each phase opens into the same kind of screen, called the <b>Workspace</b>. The pieces "
    "on it don't change phase to phase \u2014 only their contents do.", S_BODY))
story.append(image_block("02_workspace", width=6.0 * inch))
story.append(Paragraph("What each part of the Workspace does", S_H3))
story.append(bullets([
    "<b>Phase Stepper</b> (top) \u2014 shows all seven phases and which one your project is "
    "on. Every phase is open to visit at any time, so you can go back to revise earlier "
    "work or look ahead at what's coming. Phases you have finished show a tick.",
    "<b>Artifact Editor</b> (main panel) \u2014 the actual form or document for this phase: "
    "your Lean Canvas in Idea, your task list in Plan, your system diagram in Blueprint, "
    "and so on.",
    "<b>AI Mentor Panel</b> \u2014 click \u201cAsk AI Mentor\u201d next to any field for a "
    "focused critique of just that field. This is separate from the full gate check, and "
    "it's the single best habit you can build on this platform: ask early, ask often, before "
    "you ever click the gate.",
    "<b>Teacher Notes + Remarks</b> \u2014 guidance your teacher has chosen to share with you for "
    "this phase, plus any comments (your own, a peer's, or the AI's) attached to specific "
    "fields.",
    "<b>Support Panel</b> and <b>Peer Validation</b> \u2014 a place to ask for help, and a "
    "place to see what classmates think of your direction before you commit to it.",
]))
story.append(PageBreak())

# ---------------- REAL SCREENSHOTS ----------------
set_section(story, "2. How the Platform Works")
story.append(Paragraph("What this actually looks like", S_H2))
story.append(Paragraph(
    "Diagrams are useful for the concept; here's the real thing. This is the actual sign-in "
    "screen \u2014 note the Institution dropdown, since your login is always tied to your "
    "school's own account, not just an email address.", S_BODY))
story.append(image_block("shot_login", width=3.6 * inch,
                          caption="The real sign-in screen at sojip.com."))

story.append(Paragraph(
    "Once you're in, your Dashboard groups every project by the same five levels this guide "
    "uses \u2014 Beginner through Expert \u2014 so you always know roughly what depth of work "
    "you're looking at before you even open a project.", S_BODY))
story.append(image_block("shot_dashboard", width=6.3 * inch,
                          caption="The Dashboard, grouped by level (top of the Beginner and Intermediate rows shown)."))

story.append(Paragraph(
    "And here's a real Idea-phase Workspace, mid-project \u2014 the phase stepper on the "
    "left, the Lean Canvas fields in the middle (each with its own \u201cAI\u201d button), and "
    "a genuine Teacher Note on the right.", S_BODY))
story.append(image_block("shot_idea", width=6.3 * inch,
                          caption="A real Idea-phase Workspace, including an actual Teacher Note."))
story.append(PageBreak())

# ---------------- PHASE CARDS ----------------
PHASE_COLOR = TERRACOTTA

set_section(story, "3. Phase 1 \u2014 Idea")
story += section_banner("3. Phase 1 \u2014 Idea")
story += phase_card(
    1, "Idea",
    "Turn a vague notion into a claim you can defend.",
    "This is where every project either finds a real problem worth solving or quietly falls "
    "apart. The Idea phase forces you to name, specifically, who has the problem, what you're "
    "proposing to do about it, and why anyone would choose your answer over an existing one.",
    "A Lean Canvas with four fields: Problem, Solution, Unique Value, and Unfair Advantage. "
    "Short, plain writing beats long, vague writing here \u2014 the gate (and the AI Mentor) "
    "can tell the difference.",
    [
        "Name a specific person and a specific moment when they hit this problem \u2014 not "
        "\u201cpeople need better productivity tools.\u201d",
        "Write your Solution as the direct answer to your own Problem statement \u2014 read "
        "them side by side before moving on.",
        "Use \u201cAsk AI Mentor\u201d on each field individually as you write, not just once "
        "at the end \u2014 it's faster to fix one field than to rewrite the whole canvas.",
        "A field that is empty or only a few words is caught instantly by the rules \u2014 no "
        "waiting. The AI Mentor is only asked once all four fields have real content, because "
        "that is when its judgment of depth and quality is worth having.",
    ],
    [
        "Writing the Solution before really nailing the Problem \u2014 it shows, and the "
        "critique will say so.",
        "Vague Unique Value (\u201ceasy to use\u201d) instead of a specific, checkable claim.",
        "Treating Unfair Advantage as a wish list (\u201cwe'll have great marketing\u201d) "
        "instead of something true today.",
    ],
    PHASE_COLOR,
)
story.append(PageBreak())

set_section(story, "4. Phase 2 \u2014 Plan")
story += section_banner("4. Phase 2 \u2014 Plan")
story += phase_card(
    2, "Plan",
    "Turn your idea into a sequence of things you'll actually build.",
    "An idea isn't a plan. This phase makes you break the work into tasks small enough to "
    "estimate honestly, in an order that makes sense \u2014 so Development has a map instead "
    "of a vague destination.",
    "A task list \u2014 name, description, estimate in days, and whether it's a "
    "\u201cmust-have\u201d for a first working version. You can write these yourself, or ask "
    "the AI Mentor to read your Lean Canvas and propose 5\u20138 starter tasks you then edit, "
    "accept, or discard one by one.",
    [
        "Let the AI Planner give you a first draft, then edit it hard \u2014 it's a starting "
        "point, not a final answer, and it doesn't know your specific constraints.",
        "Mark only the tasks that are truly required for a first working version as "
        "must-have; everything else is a nice-to-have you can cut under time pressure.",
        "Keep estimates in days, not hours \u2014 the platform is built around a realistic "
        "pace, not a sprint.",
        "If the gate raises a follow-up question here, it's because your Plan technically "
        "has no gaps but reads as thin \u2014 add the reasoning the AI is asking for, not just "
        "more tasks.",
    ],
    [
        "A 40-task plan with no sense of priority \u2014 the AI Mentor (and your teacher) "
        "will have a hard time telling what actually matters.",
        "Tasks so big they're really phases in disguise (\u201cbuild the app\u201d) \u2014 "
        "break them down until each one is genuinely a day or few of work.",
        "Ignoring dependencies \u2014 if task B needs task A finished first, say so.",
    ],
    PHASE_COLOR,
)
story.append(Spacer(1, 6))
story.append(image_block("shot_plan", width=6.3 * inch,
                          caption="The real Plan phase \u2014 task list, \u201cGenerate tasks with AI,\u201d critical path, and timeline."))
story.append(PageBreak())

set_section(story, "5. Phase 3 \u2014 Blueprint")
story += section_banner("5. Phase 3 \u2014 Blueprint")
story += phase_card(
    3, "Blueprint",
    "Design the system before you write a line of it.",
    "Blueprint is where your Plan becomes an actual architecture: what pieces exist (a web "
    "app, an API, a database), what technology each one uses, and how they talk to each "
    "other. Skipping this is the single most common reason Development phases go badly.",
    "A system diagram: nodes (each with a kind \u2014 frontend, backend, database, and so on "
    "\u2014 a label, and a tech stack) and edges connecting them, optionally labeled with the "
    "method and path of the actual request between them.",
    [
        "Draw the diagram before you pick every technology \u2014 get the shape of the "
        "system right first, then fill in tech stacks.",
        "Use the built-in security linter alongside the AI critique \u2014 one catches "
        "structural security gaps by rule, the other reasons about your specific design.",
        "Ask the AI Mentor to critique the whole diagram once it has at least one node; "
        "read its architectural concern closely \u2014 it's usually pointing at the one "
        "decision you were least sure about yourself.",
        "Label your edges with real methods and paths (GET /api/users, not just an arrow) "
        "\u2014 it forces you to think about the actual contract between pieces.",
    ],
    [
        "A diagram with nodes but no edges \u2014 a list of technologies isn't an "
        "architecture.",
        "Copying a tech stack because it's popular rather than because it fits what this "
        "specific project needs.",
        "Skipping the security critique because the project \u201cisn't handling anything "
        "sensitive\u201d \u2014 most real breaches start exactly there.",
    ],
    PHASE_COLOR,
)
story.append(Spacer(1, 6))
story.append(image_block("shot_blueprint", width=5.6 * inch,
                          caption="A real, empty Blueprint canvas \u2014 node palette, security check, and AI architecture review all visible on the right."))
story.append(PageBreak())

set_section(story, "6. Phase 4 \u2014 Scaffold")
story += section_banner("6. Phase 4 \u2014 Scaffold")
story += phase_card(
    4, "Scaffold",
    "Generate the real, running skeleton of your project.",
    "Scaffold turns your Blueprint into an actual starter repository: pick a template that "
    "matches your design, and SOJIP generates a real GitHub repo \u2014 starter code, sensible "
    "structure, and a working CI/CD pipeline \u2014 so Development starts from something real "
    "instead of a blank folder.",
    "A generated GitHub repository. Choose from a library of templates (Next.js + FastAPI, "
    "Next.js + Node.js, React + Python, a plain Python CLI package, R + Shiny, a static site, "
    "a single HTML file, a Chrome extension, a Node.js CLI tool, an Electron desktop app, a "
    "Raspberry Pi service, and more), then configure where the repo lives and whether it's "
    "public or private.",
    [
        "Connect GitHub first \u2014 the whole phase is gated on it, and there's no reason to "
        "wait until you're ready to generate.",
        "Pick the template whose language and framework you can defend in one sentence, not "
        "the one with the most stars. If your Blueprint says FastAPI and you pick a Node "
        "template, you've already drifted from your own design.",
        "Open your Blueprint one more time right before you generate \u2014 confirm the tech "
        "stack you're about to lock in still matches what you actually designed.",
        "Read the generated README before writing a single line of feature code. A scaffold "
        "you haven't read is a debugging session waiting to happen, not a starting point.",
    ],
    [
        "Generating a repo whose stack doesn't match your Blueprint, then quietly retrofitting "
        "the diagram afterward to match whatever the template happened to generate.",
        "Treating the generated CI pipeline as decorative \u2014 it runs on every push whether "
        "you look at it or not.",
        "Picking a template for a reason you can't actually explain to a teammate or teacher.",
    ],
    PHASE_COLOR,
)
story.append(Spacer(1, 6))
story.append(image_block("shot_scaffold", width=6.3 * inch,
                          caption="The real Scaffold phase \u2014 template gallery, repository configuration, and a Teacher Note on template choice."))
story.append(PageBreak())

set_section(story, "7. Phase 5 \u2014 Development")
story += section_banner("7. Phase 5 \u2014 Development")
story += phase_card(
    5, "Development",
    "Write the code \u2014 and get a real second opinion on it.",
    "This is where the project actually gets built. SOJIP's role here isn't to write your "
    "code for you \u2014 it's to connect to your real GitHub repository and give you an AI "
    "code review on individual commits, cross-referenced against the Blueprint you already "
    "designed.",
    "A linked GitHub repository, plus a running history of commit reviews: for any commit "
    "SHA, the AI reads the actual diff, checks it against your Blueprint, and returns a "
    "pass/fail judgment with specific reasoning \u2014 saved so you (and your teacher) can "
    "see the whole history.",
    [
        "Connect GitHub once, in Settings, with your real account \u2014 the review pulls "
        "the actual diff, so there's nothing to fake here even if you wanted to.",
        "Review commits as you go, not all at once at the end \u2014 a review on a focused "
        "commit gives sharper, more specific feedback than one on a giant commit that "
        "changes everything at once.",
        "Read the reasoning even when a review passes \u2014 it often flags a real but "
        "non-blocking concern worth remembering for later.",
        "This review can take up to a couple of minutes (it's the slowest AI call on the "
        "whole platform, reading your diff and your Blueprint together) \u2014 it runs in "
        "the background, so keep working; you don't have to wait on it.",
    ],
    [
        "Requesting a review on a commit with no real diff \u2014 there's nothing for the AI "
        "to say about a commit that changes nothing.",
        "Ignoring the Blueprint cross-reference \u2014 if the review flags a mismatch with "
        "your design, that's exactly the kind of drift worth catching early.",
        "Treating a passed review as \u201cdone forever\u201d \u2014 it's a review of one "
        "commit, not a guarantee about everything that comes after it.",
    ],
    PHASE_COLOR,
)
story.append(Spacer(1, 6))
story.append(image_block("shot_development", width=5.6 * inch,
                          caption="The Development phase before a repo is linked \u2014 it points you back to Scaffold rather than leaving you guessing."))
story.append(PageBreak())

set_section(story, "8. Phase 6 \u2014 Deployment")
story += section_banner("8. Phase 6 \u2014 Deployment")
story += phase_card(
    6, "Deployment",
    "Prove your project runs somewhere real \u2014 not just on your laptop.",
    "A project that only ever runs on the machine that built it isn't finished. Deployment "
    "exists to make \u201cshipping it\u201d a real, recorded step in your journey, not an "
    "afterthought you mention in a demo.",
    "A public URL, reached one of three ways: generate a deploy script SOJIP writes for your "
    "chosen host, paste the URL of something you've already deployed elsewhere, or open the "
    "project directly in GitHub Codespaces for a zero-setup path. Completion tracks three "
    "concrete things: a first deployment attempt, the URL actually returning HTTP 200, and "
    "your environment variables documented \u2014 not an AI judgment call.",
    [
        "Hit your own real health endpoint (something like /api/v1/health), not just the "
        "homepage \u2014 a loading frontend proves static assets are served, nothing about "
        "whether your backend or database actually work.",
        "Copy real values into your platform's own secret manager \u2014 never a file that "
        "ends up committed to the repo.",
        "Use a real deployed database connection string, not a copy-pasted localhost URL "
        "that only works on your machine.",
        "Confirm you deployed from an actual commit you can name, not \u201cwhatever was on "
        "the branch when I clicked deploy.\u201d",
    ],
    [
        "Declaring success because the frontend loads, without ever hitting the API directly.",
        "Leaving required environment variables undocumented \u2014 the next person (including "
        "future you) inherits the guesswork.",
        "Recording a URL you haven't actually re-checked since the day you set it up.",
    ],
    PHASE_COLOR,
)
story.append(Spacer(1, 6))
story.append(image_block("shot_deployment", width=6.3 * inch,
                          caption="The real Deployment phase \u2014 three deploy paths, a completion checklist, and a Teacher Note on what \u201cdeployed\u201d actually means."))
story.append(PageBreak())

set_section(story, "9. Phase 7 \u2014 Maintenance")
story += section_banner("9. Phase 7 \u2014 Maintenance")
story += phase_card(
    7, "Maintenance",
    "Look back honestly \u2014 this is where the real learning gets written down.",
    "Anyone can ship something once. Maintenance is where you prove you learned something "
    "from doing it: what surprised you, what you'd do differently, and what the single "
    "biggest lesson was. This is the phase most people rush, and the one that teaches the "
    "most if you don't.",
    "A retrospective with three fields \u2014 what surprised you, what you'd do differently, "
    "and your biggest lesson \u2014 combined, at least 100 words. The AI Mentor reads all "
    "three together and either approves it or asks one honest follow-up question.",
    [
        "Write this after some real distance from finishing Development, not in the same "
        "sitting \u2014 the useful reflections take a moment to surface.",
        "Be specific: \u201cI was surprised the deployment step took longer than any single "
        "feature\u201d teaches more (to you and to anyone reading it) than \u201cI learned a "
        "lot.\u201d",
        "If the AI Mentor asks a follow-up question, answer the actual question \u2014 "
        "padding the same point with more words won't satisfy it.",
        "This critique also runs in the background \u2014 submit it and keep doing something "
        "useful while you wait for the result.",
    ],
    [
        "Writing a retrospective that's really just a summary of what you built, with no "
        "actual reflection in it.",
        "Treating the 100-word minimum as the target rather than the floor \u2014 depth "
        "matters far more than length here.",
        "Skipping this phase mentally once you've \u201cshipped\u201d \u2014 it's the one "
        "phase explicitly about becoming better at the next project, not finishing this one.",
    ],
    PHASE_COLOR,
)
story.append(Spacer(1, 6))
story.append(image_block("shot_maintenance", width=6.3 * inch,
                          caption="The real Maintenance phase \u2014 retrospective prompts, word count, and a release panel."))
story.append(PageBreak())

# ---------------- 10. UI WORKSPACE ----------------
set_section(story, "10. The UI Workspace")
story += section_banner("10. The UI Workspace",
                         "A visual builder for your product's actual interface, separate from the seven phases")
story.append(Paragraph(
    "The UI Workspace is a different kind of tool from the phase Workspace \u2014 it's "
    "reachable from any phase (the \u201cUI Workspace\u201d tab sits next to the phase list at "
    "the top of every page), and it exists to let you actually design and preview your "
    "product's interface: real components, arranged on a real canvas, independent of which "
    "of the seven phases you happen to be in.", S_BODY))
story.append(image_block("shot_uiworkspace", width=6.3 * inch,
                          caption="The UI Workspace \u2014 an empty canvas, ready for its first component."))
story.append(Paragraph("What it's for", S_H2))
story.append(bullets([
    "<b>Add component</b> \u2014 place real UI elements onto the canvas one at a time, "
    "rather than describing your interface only in prose.",
    "<b>Stacked, Grid, or Free</b> layout \u2014 choose how components arrange relative to "
    "each other, matching however your actual product will lay things out.",
    "<b>Preview</b> \u2014 see the interface as a user would, not as a list of components "
    "you've placed.",
    "<b>Download Dossier</b> \u2014 export the whole UI Workspace as a document, useful for "
    "handing your interface design to a teacher, teammate, or your own Blueprint phase for "
    "cross-reference.",
]))
story.append(Paragraph("How it fits with the seven phases", S_H2))
story.append(Paragraph(
    "The UI Workspace deliberately sits outside the phase sequence \u2014 nothing in it "
    "gates your progress, and you can open it from Idea just as easily as from Development. "
    "That's by design: your sense of what the product should actually look and feel like "
    "often starts forming long before Blueprint, and keeps evolving well after Scaffold has "
    "generated real code. Treat it as a running sketchpad for the interface itself, "
    "revisited whenever your thinking changes \u2014 not a one-time deliverable tied to a "
    "single phase.", S_BODY))
story += callout(
    "A good habit at every level",
    "Open the UI Workspace right after Blueprint, before you generate a Scaffold template. "
    "A rough pass at your actual interface often surfaces a missing screen, or a component "
    "that implies a backend endpoint your diagram never accounted for \u2014 far cheaper to "
    "notice now than after Development has started.",
    bg=TERRACOTTA_LIGHT, border=TERRACOTTA, text_color=TERRACOTTA_DARK)
story.append(PageBreak())

# ---------------- 11. AI MENTOR ----------------
set_section(story, "11. The AI Mentor")
story += section_banner("11. Getting the Most from the AI Mentor",
                         "It's a coach reading your actual work, not a magic pass/fail switch")

story.append(Paragraph(
    "The AI Mentor shows up in two different ways as you work, and it helps to know which "
    "one you're using:", S_BODY))
story.append(bullets([
    "<b>Field-level critique</b> \u2014 click \u201cAsk AI Mentor\u201d next to any single "
    "field. It reads just that field and gives you a focused note. This never affects "
    "whether a gate passes on its own \u2014 it's there purely to help you improve before you "
    "submit.",
    "<b>Gate-level review</b> \u2014 what runs when you click the actual gate-check button. "
    "On some phases (Idea, Plan, Blueprint) its judgment can genuinely change whether you "
    "pass. On others (Scaffold, Development, Maintenance today) it adds a note but the pass/"
    "fail decision is separate.",
]))

story.append(Paragraph("It runs in the background \u2014 and that's a good thing", S_H2))
story.append(Paragraph(
    "Every AI Mentor call on the platform is asynchronous: when you click Ask or Check Gate, "
    "you get a response instantly acknowledging the request, and the real answer arrives a "
    "little later \u2014 anywhere from a few seconds to around two minutes, depending on how "
    "busy the Mentor is. You're never stuck staring at a frozen page waiting for it:", S_BODY))
story.append(bullets([
    "A visible waiting state shows you it's actually working, with a Cancel button if you "
    "change your mind or want to try again.",
    "You can keep working elsewhere in the Workspace while a review is in progress.",
    "If you navigate away entirely, the result simply won't be applied to a page you're no "
    "longer looking at \u2014 nothing breaks, you just re-check when you're back.",
]))

story += callout(
    "A note on \u201cunavailable\u201d messages",
    "Once in a while you'll see a message like \u201cAI critique unavailable right now.\u201d "
    "That's the platform being honest rather than pretending everything's fine \u2014 it "
    "means the Mentor didn't answer in time or was too busy, not that something about your "
    "work was rejected. Wait a moment and try again; if it keeps happening, tell your teacher "
    "or platform admin, since it usually points to something on the server side, not "
    "anything you did.",
    bg=SLATE_100, border=SLATE_300, text_color=SLATE_700)

story.append(Paragraph("Getting genuinely useful feedback out of it", S_H2))
story.append(bullets([
    "Ask early and often at the field level \u2014 don't save your first AI conversation for "
    "the full gate check. Small, frequent critiques compound into stronger work than one "
    "big review at the end.",
    "Give it something real to react to. A field with three vague words gets a vague "
    "critique back; a specific, concrete draft gets a specific, useful one.",
    "Read the reasoning, not just the verdict. A \u201cpassed\u201d result with a note "
    "attached is still worth reading \u2014 it's telling you what would make the work "
    "stronger even though it didn't have to.",
    "Treat a follow-up question as a real question. The Mentor asks one when your answer "
    "reads as thin in a specific way \u2014 answer that specific gap, don't just restate what "
    "you already wrote in different words.",
    "Remember what it is: a mentor, not a judge acting alone. On the phases where it "
    "genuinely gates your progress, it works alongside plain deterministic rules \u2014 "
    "passing isn't about guessing what one model wants to hear.",
]))
story.append(PageBreak())

# ---------------- small table helper for the sections below ----------------
S_CELL = ParagraphStyle("Cell", fontName="Helvetica", fontSize=9, leading=12.2, textColor=SLATE_900)
S_CELL_B = ParagraphStyle("CellB", parent=S_CELL, fontName="Helvetica-Bold")
S_CELL_H = ParagraphStyle("CellH", parent=S_CELL, fontName="Helvetica-Bold", textColor=colors.white)


def info_table(rows, widths, header=None):
    data = []
    if header:
        data.append([Paragraph(h, S_CELL_H) for h in header])
    for r in rows:
        data.append([Paragraph(r[0], S_CELL_B)] + [Paragraph(c, S_CELL) for c in r[1:]])
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("ROWBACKGROUNDS", (0, 1 if header else 0), (-1, -1), [colors.white, SLATE_100]),
        ("GRID", (0, 0), (-1, -1), 0.5, SLATE_300),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]
    if header:
        style.insert(0, ("BACKGROUND", (0, 0), (-1, 0), TERRACOTTA))
    t.setStyle(TableStyle(style))
    t.spaceAfter = 12   # a bare Table (not KeepTogether) so a heading above it can bind to it
    return t


# ---------------- 12. PHASE RUSH ----------------
set_section(story, "12. Phase Rush")
story += section_banner("12. Phase Rush", "A two-minute practice round on what each gate actually checks")
story.append(Paragraph(
    "Phase Rush is a short multiple-choice quiz for each of the seven phases. Its questions are built "
    "around what really gets checked at that phase’s gate — the same rules described in the phase "
    "sections of this guide — so a round is a quick way to find out whether they have sunk in before "
    "you run a real gate check. It is practice only: playing never changes your project, your phase, "
    "or any gate result.", S_BODY))

story.append(Paragraph("How to get to it", S_H2))
story.append(bullets([
    "<b>Phase Rush</b> in the top bar of your dashboard opens a round for the phase of your first "
    "project (or Idea, if you don’t have a project yet).",
    "The <b>RUSH</b> link on a project card opens a round for <i>that</i> project’s current phase.",
    "Or go straight to a phase by address: <font face='Courier'>/games/idea</font>, "
    "<font face='Courier'>/games/plan</font>, <font face='Courier'>/games/blueprint</font> and so on.",
]))

story.append(Paragraph("How a round works", S_H2))
story.append(Paragraph(
    "You get up to five questions, shown one at a time and drawn at random from that phase’s pool. "
    "Choose an answer and the next question appears straight away — there is no feedback during the "
    "round. After the last answer the round is scored.", S_BODY))
story.append(image_block("shot_phaserush_q", width=4.4 * inch,
                          caption="A question mid-round. The counter shows where you are."))
story.append(Paragraph(
    "The result screen shows your points, how many you got right and how long it took. For every "
    "question it shows whether you were right, and when you weren’t, the correct answer plus a short "
    "explanation of the reasoning behind it.", S_BODY))
story.append(image_block("shot_phaserush_result", width=4.2 * inch,
                          caption="The result screen: one right, one wrong, with the explanation for each."))

story.append(Paragraph("Scoring", S_H2))
story.append(info_table([
    ["A correct answer", "100 points."],
    ["The time budget", "15 seconds per question. A three-question round has 45 seconds."],
    ["Going over budget", "Every extra second costs 2 points, but never more than the points you earned."],
    ["A wrong answer", "0 points, however fast. Speed cannot rescue a wrong answer."],
], [1.7 * inch, 4.6 * inch], header=["", "Rule"]))
story.append(Paragraph(
    "<b>Worked example.</b> Three right answers in 40 seconds score 300, because you stayed inside the "
    "45-second budget. The same three in 70 seconds score 250: you were 25 seconds over, and 25 × 2 is "
    "50 points off. One right answer and two wrong ones in 10 seconds scores 100.", S_BODY))

story += callout(
    "How thin it is today",
    "Each phase currently has only two or three questions, so a round is short and the same questions "
    "come back when you play again. Your scores are saved, but there is no leaderboard screen yet. "
    "Treat Phase Rush as a quick warm-up, not a measure of mastery.",
    bg=AMBER_BG, border=AMBER, text_color=colors.HexColor("#78350f"))

story.append(Paragraph("Using it well", S_H2))
story.append(bullets([
    "Play the round for your current phase <i>before</i> you run its gate check.",
    "Read the explanation for every miss. They are written as the gate’s own reasoning.",
    "If you keep missing the same question, go back to that phase’s section in this guide, then "
    "play again. You are checking understanding, not memorising answers.",
]))
story.append(PageBreak())

# ---------------- 13. RESOURCE LIBRARY AND CODE LIBRARY ----------------
set_section(story, "13. Resource Library & Code Library")
story += section_banner("13. The Resource Library and Code Library",
                         "Guides to read, explanations to look up, and code to copy")
story.append(Paragraph(
    "When you need to <i>learn</i> something rather than do something, there are three places to look, "
    "from most structured to most hands-on. Start from <b>Resources</b> in the top bar of your "
    "dashboard. The Code Library is one click further: a link at the bottom of the Resource Library, "
    "or a button on every concept page.", S_BODY))

story.append(Paragraph("The Resource Library", S_H2))
story.append(Paragraph(
    "Cards are grouped by category, and the pills across the top filter them: Platform Guide, "
    "Frontend, Backend &amp; Tooling, Infrastructure, Data, Data Science, Testing and Mobile. "
    "There are two kinds of card, and the label at the bottom tells you which:", S_BODY))
story.append(bullets([
    "<b>Open ↗</b> — a curated PDF guide. There are nine technical curriculum guides (Python, "
    "web, APIs and databases, React, Node.js, Docker, Electron, R and Raspberry Pi), each running "
    "Basics → Intermediate → Advanced with practice exercises, plus this guide, How to Use SOJIP.",
    "<b>Read the explanation</b> — an in-app concept page for one of 42 topics.",
    "Hover over a card and a line fades in saying what is behind it.",
]))
story.append(image_block("shot_resources", width=6.3 * inch,
                          caption="The Resource Library: category pills on top, one card per guide or topic."))

story.append(Paragraph("Concept pages", S_H2))
story.append(Paragraph(
    "Each concept page is a short, structured explanation: an overview, what to know first, learning "
    "objectives, the core concepts, session-by-session notes, and further reading. The button at the "
    "bottom takes you to the code for that topic.", S_BODY))
story.append(image_block("shot_concept", width=5.2 * inch,
                          caption="A concept page (Python + NumPy, in the Data Science group)."))

story.append(Paragraph("The Code Library", S_H2))
story.append(Paragraph(
    "Real, working code for each of the 42 topics, grouped by category (Data Science first: NumPy, "
    "scikit-learn, PyTorch, TensorFlow, Matplotlib and more). Every snippet has a <b>Copy</b> button "
    "that turns into <b>Copied</b> when it works, and the last block on each page is a complete "
    "hands-on project solution. A link at the top goes back to the explanation. Only working examples "
    "are included, never the deliberately broken ones you meet in lessons.", S_BODY))
story.append(image_block("shot_codelib", width=5.2 * inch,
                          caption="The Code Library for Python + NumPy: labelled snippets, each with Copy."))

story.append(Paragraph("Which one do I want?", S_H2))
story.append(info_table([
    ["A structured path with exercises", "A PDF guide (Open ↗)."],
    ["To understand what something is and why it is used", "A concept page (Read the explanation)."],
    ["Working code to start from", "The Code Library."],
], [2.9 * inch, 3.4 * inch], header=["I want…", "Go to"]))
story += callout(
    "Copy, then change something",
    "Run a snippet, then change one thing and predict what will happen before you run it again. "
    "Code you pasted without understanding becomes a bug you meet in a later phase. If a snippet "
    "isn’t clear, read its concept page first.",
    bg=TERRACOTTA_LIGHT, border=TERRACOTTA, text_color=TERRACOTTA_DARK)
story.append(PageBreak())

# ---------------- 14. TEACHER NOTES ----------------
set_section(story, "14. Teacher Notes")
story += section_banner("14. Teacher Notes",
                         "For teachers: what you share, and with whom. For students: what you see.")

story.append(Paragraph("For students", S_H2))
story.append(Paragraph(
    "Teacher Notes are guidance your teacher writes and chooses to share, attached to a specific phase "
    "(and sometimes a topic within it). The most important thing to understand about them:", S_BODY))
story += callout(
    "A note reaches you only when your teacher has sent it",
    "Writing a note and publishing it only means it is finished. It reaches students when the teacher "
    "also <i>sends</i> it, either to the whole class or to chosen students. So you may see a note a "
    "classmate doesn’t, and the other way round. If your teacher mentions a note you can’t see, it "
    "hasn’t been sent to you yet. Ask them directly rather than assuming something is broken.",
    bg=TERRACOTTA_LIGHT, border=TERRACOTTA, text_color=TERRACOTTA_DARK)
story.append(Paragraph(
    "Where you’ll find them: in the Teacher Notes panel of the Workspace, for the phase page you are "
    "on. If your class is working through a specific tech stack, you may see several notes at once — "
    "all yours to read, none mandatory in any particular order unless your teacher says so. Most notes "
    "can be downloaded as a PDF.", S_BODY))

story.append(Paragraph("The notification bell", S_H2))
story.append(Paragraph(
    "The bell near the top of your dashboard and most other pages tells you when something has "
    "happened that involves you. A number on it is how many you haven’t read yet, and it checks for "
    "new ones about every 30 seconds.", S_BODY))
story.append(image_block("shot_bell", width=4.6 * inch,
                          caption="The bell with two unread notifications."))
story.append(bullets([
    "<b>Your teacher shares a note with you</b> — it names the note.",
    "<b>Your teacher opens your project</b> — so a teacher looking at your work is never silent.",
    "<b>Your teacher moves your project on</b> to the next phase.",
    "Click a notification to read it (and, where it points to your project, to open it), or choose "
    "<b>Mark all read</b>.",
]))

story.append(Paragraph("For teachers", S_H2))
story.append(Paragraph(
    "You write every note the same way — general phase guidance, or a focused note on a technology "
    "your class is using. A note then moves through three stages, and only the last one shows it to "
    "anybody:", S_BODY))
story.append(info_table([
    ["Draft", "Still being written. Only you can see it. No rush and no risk."],
    ["Published", "Finished and ready — but <b>still invisible to students</b>. Publishing never "
                  "shows a note to anyone on its own."],
    ["Sent", "Visible to the people you sent it to, and they are notified. The row’s badge reads "
             "<i>Sent to everyone</i> or <i>Sent to N students</i>; before that it reads "
             "<i>Not sent yet</i>."],
], [1.2 * inch, 5.1 * inch], header=["Stage", "What it means"]))
story.append(image_block("shot_tn_badges", width=6.3 * inch,
                          caption="The Teacher Notes editor: each published note shows whether, and to how many, it has been sent."))
story.append(Paragraph(
    "To send a published note, press <b>Send</b> on its row. Choose <b>Entire class</b>, or "
    "<b>Selected students</b> and tick the people who should get it.", S_BODY))
story.append(image_block("shot_send_dialog", width=3.7 * inch,
                          caption="The Send dialog, set to Selected students."))
story.append(bullets([
    "Write first, publish when ready, send when you want students to see it.",
    "You can send again at any time to change who receives it. Each send starts from scratch — "
    "it <i>replaces</i> the previous list rather than adding to it — and it notifies recipients again, "
    "so don’t re-send just to tidy up.",
    "Unpublishing a note hides it from students immediately and doesn’t delete it. Publishing it "
    "again makes it visible once more to the same people it was last sent to, without a new Send.",
    "You always see every sent note, whoever it was aimed at.",
    "You can have several notes for the same phase at once. This matters most in Development, where "
    "groups may be using different tech stacks — send each stack’s note to the right students.",
    "Tag a note with a topic if it is about something specific (a framework, a tool) rather than "
    "the phase in general.",
]))
story.append(Paragraph("Looking at a student’s work", S_H2))
story.append(Paragraph(
    "On the Students page, the number of projects next to each student is a link. It lists their "
    "projects and the phase each is in; open one to view or edit it. <b>The student is notified "
    "when you open their project</b>, and again if you move it on a phase, so a teacher’s visit is "
    "never invisible to the person whose work it is. The same page lets you push a fresh project "
    "straight to a student, and press <b>Advance</b> on their project yourself.", S_BODY))
story.append(image_block("shot_students_dd", width=3.5 * inch,
                          caption="A student’s projects, opened from the Students page."))
story.append(PageBreak())

# ---------------- 12. FIVE LEVELS ----------------
set_section(story, "15. Growing Through the Levels")
story += section_banner("15. Growing Through the Levels",
                         "The same seven phases, five different depths of engagement")
story.append(Paragraph(
    "SOJIP doesn't have a formal \u201clevel\u201d setting you switch on \u2014 these five "
    "levels describe how differently the same platform serves you depending on where you "
    "are, so you can find the advice actually pitched at you instead of wading through "
    "advice for everyone at once.", S_BODY))
story.append(image_block("04_levels", width=6.3 * inch))


def level_section(name, who, focus_items, tip_items, bg, border):
    rows = []
    header = Table([[Paragraph(f'<b>{name}</b>', ParagraphStyle(
        "LvlName", fontName="Helvetica-Bold", fontSize=13, textColor=colors.white))]],
        colWidths=[6.3 * inch])
    header.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), border),
        ("LEFTPADDING", (0, 0), (-1, -1), 12),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    rows.append(header)
    rows.append(Spacer(1, 6))
    rows.append(Paragraph(f"<b>Who this is</b>: {who}", S_BODY))
    rows.append(Paragraph("<b>Focus across the seven phases</b>", S_H3))
    rows.append(bullets(focus_items))
    rows.append(Paragraph("<b>How to level up from here</b>", S_H3))
    rows.append(bullets(tip_items))
    return rows


story += level_section(
    "BEGINNER",
    "Your first project on the platform \u2014 first time through Idea, or even earlier.",
    [
        "Idea through Blueprint: focus entirely on filling every field honestly and "
        "completely before worrying about polish.",
        "At every gate: read the AI Mentor's feedback fully, even when you pass \u2014 "
        "it's teaching you what \u201cgood\u201d looks like on this platform.",
        "Scaffold onward: follow along, ask questions in the Support Panel rather than "
        "guessing when something is unclear.",
    ],
    [
        "Stop treating the gate as a single pass/fail moment \u2014 start using field-level "
        "\u201cAsk AI Mentor\u201d critiques as you write, not just at the end.",
        "Read one classmate's Peer Validation feedback and compare it to what the AI told "
        "you \u2014 notice where they agree.",
        "Once you're comfortable filling every field, start asking why each field is shaped "
        "the way it is \u2014 that curiosity is what Intermediate is built on.",
    ],
    TERRACOTTA_LIGHT, TERRACOTTA,
)

story += level_section(
    "INTERMEDIATE",
    "You've completed at least one full project, or one phase deeply enough to see the "
    "pattern.",
    [
        "Idea/Plan: start writing sharper, narrower claims instead of ones broad enough to "
        "always be technically true.",
        "Blueprint: read the AI's architectural critique closely enough to disagree with it "
        "sometimes \u2014 and be ready to explain why.",
        "Development/Maintenance: use Peer Validation actively, not just when required \u2014 "
        "read what other people are building and let it sharpen your own thinking.",
    ],
    [
        "Push past \u201ctechnically passes\u201d \u2014 revise a field after a gate passes if "
        "you know, honestly, it could be stronger.",
        "Start connecting GitHub and using real commit reviews even before your class formally "
        "reaches Development.",
        "Try explaining a gate's feedback to a classmate stuck on the same phase \u2014 "
        "teaching it is the fastest way to actually own it.",
    ],
    colors.HexColor("#fde68a"), colors.HexColor("#92400e"),
)

story += level_section(
    "ADVANCED",
    "Comfortable across all seven phases; ready to use the platform's deeper tools well.",
    [
        "Blueprint: use the security linter and the AI critique together as a real design "
        "review, not a formality \u2014 resolve every flag with a decision, not a shrug.",
        "Development: review every meaningful commit, not just milestones \u2014 use the "
        "history of reviews as a running design conversation with yourself.",
        "Deployment: treat this as a real launch, including checking your own live URL from "
        "a different network before calling it done.",
    ],
    [
        "Start mentoring a Beginner or Intermediate classmate through a gate you've already "
        "cleared \u2014 notice what you now do automatically that they haven't learned yet.",
        "Push your Maintenance retrospectives past description into genuine judgment: what "
        "would you build differently architecturally, not just differently in the moment.",
        "Start thinking about what you'd write in a Teacher Note if you were teaching this "
        "phase \u2014 that's the Professional/Expert mindset starting to form.",
    ],
    colors.HexColor("#bbf7d0"), colors.HexColor("#166534"),
)

story += level_section(
    "PROFESSIONAL",
    "Using SOJIP to structure a real project \u2014 your own, a client's, or one you're "
    "responsible for shipping.",
    [
        "Plan: treat estimates as commitments you'll be held to, not guesses \u2014 the "
        "AI Planner's draft is a starting point for negotiation with reality, not a plan.",
        "Development/Deployment: this is where SOJIP stops being a learning exercise and "
        "starts being your actual project-management backbone \u2014 use commit review as "
        "real code review, and Deployment's record as your actual deployment log.",
        "Maintenance: write retrospectives you'd be comfortable showing a future employer or "
        "client \u2014 honest, specific, and genuinely reflective of what shipping this "
        "taught you.",
    ],
    [
        "Own the full lifecycle deliberately \u2014 notice where your own process deviates "
        "from the platform's structure, and have a real reason for every deviation.",
        "Use what you've learned to write a Teacher Note or mentor someone earlier in the "
        "journey \u2014 you now have the standing to.",
        "Start noticing where the platform itself could be better \u2014 that instinct is "
        "exactly what Expert users bring back into the community.",
    ],
    colors.HexColor("#bfdbfe"), colors.HexColor("#1e3a8a"),
)

story += level_section(
    "EXPERT",
    "Teaching, mentoring, or shaping how others use SOJIP \u2014 a teacher, a lead student, "
    "or an experienced professional guiding a team through it.",
    [
        "Across every phase: your job shifts from doing the work to curating what others "
        "see \u2014 which Teacher Notes get published, when, and to whom.",
        "Gates: know precisely which ones involve the AI (Idea, Plan and Blueprint, once the "
        "rules are met; Maintenance always reviews the retrospective) and which are rules-only "
        "(Scaffold and Deployment; Development has no gate), so you set expectations "
        "accurately for the people you're guiding.",
        "AI Mentor: treat it as a second opinion you're actively supervising, not a black "
        "box \u2014 you're the one who notices if its feedback is consistently missing "
        "something for your specific class or project.",
    ],
    [
        "Write Teacher Notes that teach the reasoning behind a phase, not just the mechanics "
        "\u2014 the people who need you most are the Beginners reading them.",
        "Time your sending deliberately: a note sent too early can short-circuit a "
        "student's own thinking; too late, and they've already struggled unnecessarily.",
        "Stay a learner yourself \u2014 the fastest way to lose credibility at this level is "
        "to stop noticing when the platform (or your own guidance) genuinely needs to "
        "improve.",
    ],
    colors.HexColor("#e9d5ff"), colors.HexColor("#581c87"),
)
story.append(PageBreak())

# ---------------- 13. QUICK REFERENCE ----------------
set_section(story, "16. Quick Reference")
story += section_banner("16. Quick Reference Card", "Keep this page open while you work")

ref_data = [
    ["Phase", "You produce", "Gate depends on AI?"],
    ["Idea", "Lean Canvas (4 fields)", "Yes, when all 4 are filled"],
    ["Plan", "Task list", "Yes, when complete"],
    ["Blueprint", "System diagram", "Yes, when complete"],
    ["Scaffold", "Generated GitHub repo", "No \u2014 deterministic only"],
    ["Development", "Commit reviews", "Feedback only, not gating"],
    ["Deployment", "A real, live URL", "No \u2014 deterministic only"],
    ["Maintenance", "Retrospective (100+ words)", "Yes, always"],
]
ref_table = Table(ref_data, colWidths=[1.4 * inch, 2.7 * inch, 2.2 * inch])
ref_table.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), TERRACOTTA),
    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
    ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
    ("FONTSIZE", (0, 0), (-1, -1), 9),
    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, SLATE_100]),
    ("GRID", (0, 0), (-1, -1), 0.5, SLATE_300),
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("TOPPADDING", (0, 0), (-1, -1), 7),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ("LEFTPADDING", (0, 0), (-1, -1), 8),
]))
story.append(ref_table)
story.append(Spacer(1, 16))

story.append(Paragraph("The habits that matter at every level", S_H2))
story.append(bullets([
    "Ask the AI Mentor field-by-field, before you ever click the full gate check.",
    "Read feedback even when you pass \u2014 a pass with a note is still useful information.",
    "Treat a follow-up question as specific, not generic \u2014 answer the actual gap.",
    "Keep GitHub connected from the moment you're able to \u2014 Development depends on it.",
    "Re-visit your own deployed URL after recording it \u2014 don't just trust the setup step.",
    "Write your Maintenance retrospective with real distance from finishing, not the same day.",
]))
story.append(Spacer(1, 10))
story.append(Paragraph("If something feels stuck", S_H2))
story.append(bullets([
    "AI Mentor slow or \u201cunavailable\u201d? Wait a moment and retry \u2014 it's not a "
    "verdict on your work, and most gates fall back gracefully on their own.",
    "Gate seems impossible to pass? Re-read the specific reason given \u2014 it's telling "
    "you exactly what's missing, not leaving you to guess.",
    "A phase seems to require something you haven't done yet (GitHub connected, a Scaffold "
    "generated)? Read the specific prompt it gives you \u2014 phases are gated on real "
    "prerequisites, not hidden requirements.",
    "Still stuck? Use the Support Panel, or ask your teacher \u2014 a Teacher Note may "
    "already answer exactly this.",
]))
story.append(PageBreak())

# ---------------- 14. FAQ ----------------
set_section(story, "17. Troubleshooting & FAQ")
story += section_banner("17. Troubleshooting &amp; FAQ")

faqs = [
    ("Why can't I see a Teacher Note my teacher mentioned?",
     "It almost certainly hasn't been sent to you. A teacher can write a note, publish it, and "
     "still choose who receives it, so a note can be visible to some students and not others. "
     "Ask your teacher directly rather than assuming something is broken."),
    ("Does Phase Rush affect my project or my gates?",
     "No. It is practice only: nothing you score changes your project, your phase or any gate "
     "result. Today each phase has just two or three questions, so treat it as a warm-up."),
    ("What is the number on the bell?",
     "How many notifications you haven't read yet, such as a teacher sending you a note, opening "
     "your project, or moving it on a phase. Click the bell to read them, or choose Mark all read."),
    ("The AI Mentor is taking a long time \u2014 is it stuck?",
     "Probably not. Answers can take anywhere from a few seconds to around two minutes "
     "depending on how busy it is, and the waiting screen should show real progress. If you "
     "want to stop waiting, use Cancel and try again in a moment rather than assuming it has "
     "frozen."),
    ("Why did I pass a gate but still get a note from the AI?",
     "A pass with a note is normal and useful \u2014 it means your work cleared the bar but "
     "the Mentor still saw something worth telling you. Read it; it's free improvement "
     "advice with no downside."),
    ("Can the AI Mentor fail me even if I filled in everything?",
     "On Idea, Plan, and Blueprint, yes \u2014 it's genuinely reading for depth and quality, "
     "not just presence. On the other phases, its feedback is separate from the pass/fail "
     "decision. Section 16's table shows exactly which is which."),
    ("Why can't I generate a repository in Scaffold?",
     "You need GitHub connected first \u2014 the whole phase is gated on it. Connect your "
     "account (Settings, or the prompt Scaffold itself shows you), then the template gallery "
     "becomes available."),
    ("Why don't I see an Advance button?",
     "It appears only on the page of the phase your project is currently on, and only for the "
     "project's owner or a teacher. If you're looking at an earlier or later phase, or at "
     "someone else's project, there's nothing to press there."),
    ("What happens if I press Advance before I'm ready?",
     "Nothing moves. You get a short list of exactly what's still missing. On the Idea phase, "
     "once the rules are satisfied the AI Mentor also reviews your canvas, which can take a "
     "moment; you'll see a \u201cChecking your work\u201d message while it does."),
    ("Do I have to use the AI-proposed tasks in Plan exactly as given?",
     "No \u2014 treat the AI Planner's list as a first draft. Edit, discard, and add tasks "
     "freely; nothing is saved until you explicitly accept it."),
    ("What happens if I navigate away while the AI is still thinking?",
     "Nothing breaks. The result simply won't apply to a page you've left \u2014 come back "
     "and re-check whenever you're ready."),
    ("I'm a teacher \u2014 can I publish a note to just one topic instead of a whole phase?",
     "Yes. Tag a note with a specific topic (a framework or tool your class is using) rather "
     "than leaving it general, and only students working on that topic will see it as "
     "relevant to their context."),
]
for q, a in faqs:
    story.append(Paragraph(f"<b>Q: {q}</b>", ParagraphStyle(
        "FAQQ", fontName="Helvetica-Bold", fontSize=10.3, leading=14, textColor=TERRACOTTA_DARK,
        spaceBefore=10, spaceAfter=3)))
    story.append(Paragraph(f"A: {a}", S_BODY))

story.append(Spacer(1, 20))
story.append(HRFlowable(width="100%", thickness=0.6, color=SLATE_300))
story.append(Spacer(1, 10))
story.append(Paragraph(
    "Whatever level you're reading this at \u2014 first canvas or fiftieth retrospective "
    "\u2014 the platform is built around the same honest idea: real feedback, at every step, "
    "from both plain rules and a mentor that actually reads your work. Go build something "
    "worth the seven phases.", S_ITALIC))
story.append(Spacer(1, 6))
story.append(Paragraph("sojip.com", ParagraphStyle(
    "ClosingURL", fontName="Helvetica-Bold", fontSize=11, textColor=TERRACOTTA_DARK)))

print(f"Full document assembled: {len(story)} flowables")


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    GuideDoc(OUT).build(story)
    print(f"Built {OUT}")
