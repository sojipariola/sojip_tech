# -*- coding: utf-8 -*-
"""Generate the diagrams used in sojip.pdf."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle, RegularPolygon
from matplotlib.lines import Line2D
import matplotlib.font_manager as fm

# ---- palette (matching SOJIP's own terracotta/slate UI) ----
TERRACOTTA = "#c2673d"
TERRACOTTA_DARK = "#8a4525"
TERRACOTTA_LIGHT = "#f7e6da"
SLATE_900 = "#0f172a"
SLATE_700 = "#334155"
SLATE_500 = "#64748b"
SLATE_300 = "#cbd5e1"
SLATE_100 = "#f1f5f9"
WHITE = "#ffffff"
EMERALD = "#059669"
RED = "#dc2626"
AMBER = "#d97706"

plt.rcParams["font.family"] = "DejaVu Sans"


def box(ax, x, y, w, h, text, fc=WHITE, ec=SLATE_700, tc=SLATE_900, fs=10, bold=False, lw=1.6, rounding=0.06):
    b = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.02,rounding_size={rounding}",
        linewidth=lw, edgecolor=ec, facecolor=fc, zorder=2,
    )
    ax.add_patch(b)
    ax.text(
        x + w / 2, y + h / 2, text,
        ha="center", va="center", fontsize=fs, color=tc,
        fontweight="bold" if bold else "normal", zorder=3, wrap=True,
    )
    return b


def arrow(ax, x1, y1, x2, y2, color=SLATE_500, lw=2.0, style="-|>"):
    a = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle=style, mutation_scale=16,
        linewidth=lw, color=color, zorder=1,
    )
    ax.add_patch(a)


def save(fig, name):
    fig.savefig(os.path.join(os.path.dirname(os.path.abspath(__file__)), "diagrams", f"{name}.png"),
                dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", name)


# ======================================================================
# 1. The seven-phase pipeline
# ======================================================================
fig, ax = plt.subplots(figsize=(11, 3.6))
ax.set_xlim(0, 11)
ax.set_ylim(0, 3.6)
ax.axis("off")

phases = ["Idea", "Plan", "Blueprint", "Scaffold", "Development", "Deployment", "Maintenance"]
n = len(phases)
box_w, box_h = 1.12, 1.0
gap = 0.5
total_w = n * box_w + (n - 1) * gap
start_x = (11 - total_w) / 2
y = 1.6

for i, name in enumerate(phases):
    x = start_x + i * (box_w + gap)
    fc = TERRACOTTA if i == 0 else WHITE
    tc = WHITE if i == 0 else SLATE_900
    box(ax, x, y, box_w, box_h, name, fc=fc, ec=TERRACOTTA_DARK if i == 0 else SLATE_700, tc=tc, fs=9.3, bold=True)
    if i < n - 1:
        gx1 = x + box_w
        gx2 = x + box_w + gap
        gy = y + box_h / 2
        cx = (gx1 + gx2) / 2
        arrow(ax, gx1 + 0.03, gy, cx - 0.14, gy, lw=1.6, color=SLATE_500)
        arrow(ax, cx + 0.14, gy, gx2 - 0.03, gy, lw=1.6, color=SLATE_500)
        diamond = RegularPolygon((cx, gy), numVertices=4, radius=0.19, orientation=0.785,
                                  facecolor=AMBER, edgecolor=TERRACOTTA_DARK, zorder=4, linewidth=1.8)
        ax.add_patch(diamond)

ax.text(11 / 2, y + box_h + 0.65, "The SOJIP Journey: Seven Phases, Each Guarded by a Gate",
        ha="center", fontsize=13.5, fontweight="bold", color=SLATE_900)
ax.text(11 / 2, y - 0.5, "\u25c6  = a gate: deterministic checks + the AI Mentor decide whether you're ready to move on",
        ha="center", fontsize=9.2, color=SLATE_700, style="italic")
save(fig, "01_pipeline")

# ======================================================================
# 2. The Workspace UI layout
# ======================================================================
fig, ax = plt.subplots(figsize=(9, 6.4))
ax.set_xlim(0, 9)
ax.set_ylim(0, 6.4)
ax.axis("off")

# outer browser frame
box(ax, 0.2, 0.2, 8.6, 6.0, "", fc=SLATE_100, ec=SLATE_300, lw=1.4, rounding=0.03)
# top bar: phase stepper
box(ax, 0.4, 5.65, 8.2, 0.4, "Phase Stepper  —  Idea > Plan > Blueprint > Scaffold > ...", fc=WHITE, ec=SLATE_300, fs=8.5, tc=SLATE_700)

# left: artifact editor (large)
box(ax, 0.4, 1.5, 4.9, 3.95, "", fc=WHITE, ec=SLATE_300)
ax.text(0.6, 5.2, "Artifact Editor", fontsize=10.5, fontweight="bold", color=SLATE_900)
ax.text(0.6, 4.85, "(e.g. Lean Canvas, Blueprint diagram,\nRetrospective — one per phase)", fontsize=8.5, color=SLATE_700)
for i, field in enumerate(["Problem", "Solution", "Unique Value", "Unfair Advantage"]):
    fy = 4.3 - i * 0.62
    box(ax, 0.6, fy, 2.3, 0.42, field, fc=SLATE_100, ec=SLATE_300, fs=8, tc=SLATE_700)
    box(ax, 3.05, fy, 2.05, 0.42, "Ask AI Mentor \u270e", fc=TERRACOTTA_LIGHT, ec=TERRACOTTA, fs=7.8, tc=TERRACOTTA_DARK)

# right top: AI Mentor panel
box(ax, 5.45, 3.55, 3.35, 1.9, "", fc=WHITE, ec=TERRACOTTA)
ax.text(5.63, 5.28, "AI Mentor Panel", fontsize=10, fontweight="bold", color=TERRACOTTA_DARK)
ax.text(5.63, 4.75, "Field-by-field critique.\nAsync — runs in the\nbackground, you keep\nworking while it thinks.", fontsize=7.8, color=SLATE_700, va="top")
box(ax, 5.63, 3.72, 3.0, 0.42, "\u2713 Gate check: Passed", fc="#dcfce7", ec=EMERALD, fs=8, tc="#166534")

# right bottom: Teacher Notes + Remarks
box(ax, 5.45, 1.5, 3.35, 1.85, "", fc=WHITE, ec=SLATE_300)
ax.text(5.63, 3.15, "Teacher Notes  +  Remarks", fontsize=10, fontweight="bold", color=SLATE_900)
ax.text(5.63, 2.6, "Only notes your teacher has\npublished appear here — nothing\nis pushed to you without them\nchoosing to share it.", fontsize=8, color=SLATE_700, va="top")

# bottom: support / danger zone strip
box(ax, 0.4, 0.4, 8.4, 0.9, "", fc=WHITE, ec=SLATE_300)
ax.text(0.6, 1.05, "Support Panel", fontsize=9, fontweight="bold", color=SLATE_900)
ax.text(0.6, 0.72, "Stuck? Ask a question here.", fontsize=7.8, color=SLATE_700)
ax.text(4.7, 1.05, "Peer Validation", fontsize=9, fontweight="bold", color=SLATE_900)
ax.text(4.7, 0.72, "See what classmates think.", fontsize=7.8, color=SLATE_700)

ax.text(4.5, 6.15, "The Phase Workspace: Everything You Need on One Screen", ha="center",
        fontsize=12.5, fontweight="bold", color=SLATE_900)
save(fig, "02_workspace")

# ======================================================================
# 3. The Gate mechanism
# ======================================================================
fig, ax = plt.subplots(figsize=(9, 4.6))
ax.set_xlim(0, 9)
ax.set_ylim(0, 4.6)
ax.axis("off")

box(ax, 0.3, 1.9, 1.7, 0.9, "You click\n\u201cCheck Gate\u201d", fc=WHITE, ec=SLATE_700, fs=9, bold=True)
arrow(ax, 2.0, 2.35, 2.75, 2.35)

box(ax, 2.75, 2.9, 2.5, 0.85, "Deterministic Checks\n(required fields filled,\nword counts, structure)", fc=SLATE_100, ec=SLATE_700, fs=8.3)
box(ax, 2.75, 1.0, 2.5, 0.85, "AI Mentor Review\n(quality, depth,\nfollow-up questions)", fc=TERRACOTTA_LIGHT, ec=TERRACOTTA, fs=8.3)

arrow(ax, 5.25, 3.3, 6.0, 2.6)
arrow(ax, 5.25, 1.4, 6.0, 2.1)

diamond = RegularPolygon((6.35, 2.35), numVertices=4, radius=0.55, orientation=0.785,
                          facecolor=AMBER, edgecolor=TERRACOTTA_DARK, linewidth=1.6, zorder=3)
ax.add_patch(diamond)
ax.text(6.35, 2.35, "Both\nagree?", ha="center", va="center", fontsize=8.2, fontweight="bold", color=SLATE_900, zorder=4)

arrow(ax, 6.9, 2.75, 7.7, 3.35, color=EMERALD)
box(ax, 7.7, 3.15, 1.1, 0.6, "PASS\nyou can\nadvance", fc="#dcfce7", ec=EMERALD, fs=7.6, tc="#166534", bold=True)

arrow(ax, 6.9, 1.95, 7.7, 1.35, color=RED)
box(ax, 7.7, 0.95, 1.1, 0.6, "NOT YET\nkeep\nrefining", fc="#fee2e2", ec=RED, fs=7.6, tc="#991b1b", bold=True)

ax.text(4.5, 4.25, "How a Gate Decides: Rules + AI, Never AI Alone",
        ha="center", fontsize=12.5, fontweight="bold", color=SLATE_900)
ax.text(4.5, 0.35, "If the AI Mentor is briefly unavailable, most gates fall back to the deterministic\n"
                    "checks alone rather than blocking you indefinitely.",
        ha="center", fontsize=8, color=SLATE_700, style="italic")
save(fig, "03_gate")

# ======================================================================
# 4. Skill-level ladder
# ======================================================================
import textwrap

fig, ax = plt.subplots(figsize=(9, 4.6))
ax.set_xlim(0, 9)
ax.set_ylim(0, 4.6)
ax.axis("off")

levels = [
    ("BEGINNER", "Fill each field. Read every AI tip. One phase at a time.", TERRACOTTA_LIGHT, TERRACOTTA_DARK),
    ("INTERMEDIATE", "Ask follow-up questions. Revise before advancing. Use peer validation.", "#fde68a", "#92400e"),
    ("ADVANCED", "Link GitHub. Use commit reviews. Read the Blueprint critique closely.", "#bbf7d0", "#166534"),
    ("PROFESSIONAL", "Own the full lifecycle: deploy, monitor, write real retrospectives.", "#bfdbfe", "#1e3a8a"),
    ("EXPERT", "Mentor others. Curate Teacher Notes. Shape how your class uses SOJIP.", "#e9d5ff", "#581c87"),
]
n = len(levels)
step_w = 1.55
gap = 0.12
h = 2.5
y0 = 0.5
start_x = (9 - (n * step_w + (n - 1) * gap)) / 2

# faint ascending arrow behind the boxes, purely decorative
ax.annotate("", xy=(8.5, 4.25), xytext=(0.5, 0.65),
            arrowprops=dict(arrowstyle="-|>", color=SLATE_300, lw=10,
                             connectionstyle="arc3,rad=-0.08"), zorder=0)

for i, (label, desc, fc, tc) in enumerate(levels):
    x = start_x + i * (step_w + gap)
    box(ax, x, y0, step_w, h, "", fc=fc, ec=tc, lw=1.6)
    ax.text(x + step_w / 2, y0 + h - 0.32, label, ha="center", va="top",
            fontsize=9.2, fontweight="bold", color=tc)
    wrapped = textwrap.fill(desc, width=20)
    ax.text(x + step_w / 2, y0 + h - 0.7, wrapped, ha="center", va="top",
            fontsize=7.6, color=tc, linespacing=1.5)

ax.text(4.5, 4.5, "Five Levels, One Platform", ha="center", fontsize=13, fontweight="bold", color=SLATE_900)
save(fig, "04_levels")

print("all diagrams written")
