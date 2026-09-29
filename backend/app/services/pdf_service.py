"""
Reusable markdown -> PDF rendering, built on pandoc + XeLaTeX.

This is deliberately generic — render_markdown_to_pdf() takes plain
title/subtitle/body/sections and knows nothing about teacher notes,
retrospectives, or any other SOJIP concept. Anything in the app that
wants a downloadable PDF from markdown-ish content can call it.

Requires `pandoc`, `texlive-xetex`, `lmodern`, and `fonts-dejavu-core` to
be installed in the runtime image (see Dockerfile.dev) — this module
raises a clear PdfGenerationError rather than a bare CalledProcessError
if pandoc itself isn't on PATH, so a missing system dependency fails
with an actionable message instead of a confusing 500.
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

PANDOC_TIMEOUT_SECONDS = 30


class PdfGenerationError(Exception):
    """Raised when pandoc/XeLaTeX fails, times out, or isn't installed."""


def _pandoc_available() -> bool:
    return shutil.which("pandoc") is not None


def render_markdown_to_pdf(
    title: str,
    body_markdown: str,
    *,
    subtitle: str | None = None,
    sections: list[tuple[str, str]] | None = None,
) -> bytes:
    """
    Render a title + markdown body (+ optional extra named sections) to a
    PDF and return the raw bytes.

    `sections` is a list of (heading, markdown_content) pairs appended
    after the main body — e.g. [("Resources", "- [The Mom Test](https://...)")].

    Title/subtitle are written as plain Markdown headers rather than a
    pandoc YAML title block, specifically so arbitrary teacher-authored
    text (which may contain colons, quotes, or other YAML-sensitive
    characters) never has to be escaped into a YAML frontmatter block.
    """
    if not _pandoc_available():
        raise PdfGenerationError(
            "pandoc is not installed in this environment. Add `pandoc "
            "texlive-xetex texlive-latex-base texlive-fonts-recommended "
            "lmodern fonts-dejavu-core` to the image (see Dockerfile.dev)."
        )

    parts = [f"# {title}\n"]
    if subtitle:
        parts.append(f"*{subtitle}*\n")
    parts.append(body_markdown.strip() + "\n")
    for heading, content in sections or []:
        parts.append(f"\n## {heading}\n\n{content.strip()}\n")
    full_markdown = "\n".join(parts)

    with tempfile.TemporaryDirectory(prefix="sojip-pdf-") as tmp:
        tmp_path = Path(tmp)
        md_path = tmp_path / "input.md"
        pdf_path = tmp_path / "output.pdf"
        md_path.write_text(full_markdown, encoding="utf-8")

        cmd = [
            "pandoc", str(md_path), "-o", str(pdf_path),
            "--pdf-engine=xelatex",
            "-V", "geometry:margin=1in",
            "-V", "mainfont=DejaVu Sans",
            "-V", "monofont=DejaVu Sans Mono",
            "-V", "colorlinks=true",
            "--highlight-style=tango",
        ]
        try:
            result = subprocess.run(
                cmd, capture_output=True, timeout=PANDOC_TIMEOUT_SECONDS, text=True,
            )
        except subprocess.TimeoutExpired as e:
            raise PdfGenerationError(
                f"pandoc timed out after {PANDOC_TIMEOUT_SECONDS}s"
            ) from e

        if result.returncode != 0 or not pdf_path.exists():
            raise PdfGenerationError(
                f"pandoc failed (exit {result.returncode}): {result.stderr[-2000:]}"
            )

        return pdf_path.read_bytes()
