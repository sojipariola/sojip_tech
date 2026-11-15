"""Student- and teacher-written text must not be able to run TeX on the server."""
import shutil
import subprocess

import pytest

from app.services import pdf_service
from app.services.pdf_service import PdfGenerationError, render_markdown_to_pdf

needs_pdf_toolchain = pytest.mark.skipif(
    not (shutil.which("pandoc") and shutil.which("xelatex") and shutil.which("pdftotext")),
    reason="pandoc, xelatex and pdftotext are needed for the end-to-end PDF checks",
)

MARKER = "SOJIPSECRETMARKER"


def _text_of(pdf: bytes, tmp_path) -> str:
    path = tmp_path / "out.pdf"
    path.write_bytes(pdf)
    out = subprocess.run(["pdftotext", str(path), "-"], capture_output=True, text=True).stdout
    return out.replace(" ", "").replace("\n", "")


def test_raw_latex_is_switched_off_in_the_pandoc_command(monkeypatch):
    captured = {}

    def fake_run(cmd, **kwargs):
        captured["cmd"], captured["env"] = cmd, kwargs.get("env")
        raise subprocess.TimeoutExpired(cmd, 1)

    monkeypatch.setattr(pdf_service, "_pandoc_available", lambda: True)
    monkeypatch.setattr(pdf_service.subprocess, "run", fake_run)
    with pytest.raises(PdfGenerationError):
        render_markdown_to_pdf("T", "body")

    cmd = captured["cmd"]
    fmt = cmd[cmd.index("--from") + 1]
    assert "-raw_tex" in fmt and "-raw_attribute" in fmt
    assert "--pdf-engine-opt=-no-shell-escape" in cmd
    assert captured["env"]["openin_any"] == "p"
    assert captured["env"]["openout_any"] == "p"
    assert captured["env"]["shell_escape"] == "f"


@needs_pdf_toolchain
@pytest.mark.parametrize("template", [
    "Hello\n\n\\input{{{path}}}\n",                      # raw LaTeX block
    "Hello \\input{{{path}}} there",                     # raw LaTeX inline
    "```{{=latex}}\n\\input{{{path}}}\n```",             # raw attribute block
    "$\\input{{{path}}}$",                               # inside maths
    "$$\\text{{\\input{{{path}}}}}$$",                   # inside display maths
    "$\\newread\\f\\openin\\f={path} \\read\\f to\\x \\text{{\\x}}$",
])
def test_a_file_on_the_server_cannot_be_pulled_into_a_pdf(tmp_path, template):
    secret = tmp_path / "secret.txt"
    secret.write_text(MARKER)
    try:
        pdf = render_markdown_to_pdf("T", template.format(path=secret))
    except PdfGenerationError:
        return  # refusing to render is fine; leaking is not
    assert MARKER not in _text_of(pdf, tmp_path)


@needs_pdf_toolchain
def test_ordinary_notes_still_render(tmp_path):
    body = (
        "Some *markdown* with `code`, a [link](https://example.com) and $x^2$.\n\n"
        "- one\n- two\n\n```python\nprint('hi')\n```\n\n"
        "A Windows path C:\\Users\\name and a regex \\d+ are just text.\n"
    )
    text = _text_of(render_markdown_to_pdf("Notes", body, subtitle="Week 1"), tmp_path)
    assert "Notes" in text and "Week1" in text and "print('hi')" in text
    assert "C:\\Users\\name" in text
