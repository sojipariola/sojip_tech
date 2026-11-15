#!/usr/bin/env python3
"""
Lay-out audit for the resource PDFs. Needs pypdf (a dev tool, not a runtime dependency).

    python3 tools/resource-pdfs/audit_pdfs.py [folder]

Reads each PDF's text WITH its font and position and reports, per document:
  * stranded headings  - a bold heading that is the lowest thing on a page, so its content
                         starts on the next one
  * near-empty pages   - text fills less than MIN_FILL of the body area (cover, last page and
                         pages that hold an image excluded).
                         Measured by vertical extent, not character count: a page of code is full but has few characters.
(Code lines too wide for the page are reported by the build itself, which wraps them at spaces.)
Exit code 1 if anything is found.
"""
import os
import sys

from pypdf import PdfReader

MIN_FILL = 0.35                      # a page's text should span at least this much of the body area
FOOTER_Y, HEADER_Y = 52, 735        # points; anything outside is running header/footer
BODY_HEIGHT = 792 - 2 * 0.85 * 72   # usable height of the body frame on a Letter page


def page_chunks(page):
    chunks = []

    def visit(text, cm, tm, font, size):
        if text and text.strip():
            y = cm[5] + tm[5] if cm else tm[5]
            name = (font or {}).get("/BaseFont", "") if font else ""
            chunks.append((y, text.strip(), str(name), size or 0))

    page.extract_text(visitor_text=visit)
    return chunks


def audit(path):
    r = PdfReader(path)
    findings = []
    for n, page in enumerate(r.pages, 1):
        body = [c for c in page_chunks(page) if FOOTER_Y < c[0] < HEADER_Y]
        if not body:
            continue
        span = max(c[0] for c in body) - min(c[0] for c in body)
        if 1 < n < len(r.pages) and span / BODY_HEIGHT < MIN_FILL and not page.images:
            findings.append(f"p{n}: near-empty page (text fills {span / BODY_HEIGHT:.0%} of the body area)")
        lowest = min(c[0] for c in body)
        last_line = [c for c in body if abs(c[0] - lowest) < 2
                     and c[1] != "sojip.com" and not c[1].isdigit() and not c[1].startswith("Page ")]
        if any("Bold" in c[2] and c[3] >= 11 for c in last_line):
            findings.append(f"p{n}: heading stranded at the foot of the page: {last_line[0][1][:60]!r}")
    return len(r.pages), findings


if __name__ == "__main__":
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "..", "backend", "static", "resources")
    bad = 0
    for f in sorted(os.listdir(folder)):
        if not f.endswith(".pdf"):
            continue
        pages, findings = audit(os.path.join(folder, f))
        print(f"{f:40} {pages:2} pages   {'OK' if not findings else str(len(findings)) + ' issue(s)'}")
        for x in findings:
            print("     -", x)
        bad += len(findings)
    print(f"\n{bad} layout issue(s) in total")
    sys.exit(1 if bad else 0)
