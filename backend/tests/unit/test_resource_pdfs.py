"""
The Resource Library's PDF cards link to backend/static/resources/<slug>.pdf.

Following a link proves that *a* file answers. A link check cannot tell a real guide from the
wrong file, an empty placeholder, or a document that teaches something false. So:

  1. Always on, no extra dependencies: each card's file exists, is a real PDF, carries the card's
     own title in its metadata, and has a plausible length. The title check is what catches a
     document filed under the wrong card.
  2. When pypdf is installed (pip install pypdf), the text of each document is checked for the
     specific mistakes that once shipped in these guides, so they can't quietly return. Each
     entry below says what went wrong. Without pypdf these tests are skipped, not failed.

To rebuild the documents: `make resource-pdfs` (see tools/README.md).
"""
import hashlib
import re
from pathlib import Path

import pytest

from app.utils.seed_resources import RESOURCES

RESOURCE_DIR = Path(__file__).resolve().parents[2] / "static" / "resources"
SLUGS = [spec["slug"] for spec in RESOURCES]

# The curriculum guides run Basics, Intermediate, Advanced; the platform guide is far longer.
MIN_PAGES = {"how-to-use-sojip": 30}
DEFAULT_MIN_PAGES = 5


def _data(slug: str) -> bytes:
    return (RESOURCE_DIR / f"{slug}.pdf").read_bytes()


@pytest.mark.parametrize("spec", RESOURCES, ids=SLUGS)
def test_card_links_to_a_real_pdf(spec):
    path = RESOURCE_DIR / f"{spec['slug']}.pdf"
    assert path.is_file(), f"{spec['title']!r} links to {path.name}, which does not exist"
    data = path.read_bytes()
    assert data.startswith(b"%PDF-"), f"{path.name} is not a PDF"
    assert len(data) > 8_000, f"{path.name} is only {len(data)} bytes: a placeholder, not a guide"


@pytest.mark.parametrize("spec", RESOURCES, ids=SLUGS)
def test_pdf_is_titled_like_its_card(spec):
    match = re.search(rb"/Title \((.*?)\)", _data(spec["slug"]))
    assert match, f"{spec['slug']}.pdf has no embedded title (a viewer would show it untitled)"
    title = re.sub(rb"\\(.)", rb"\1", match.group(1)).decode("latin-1")
    assert title == spec["title"], (
        f"{spec['slug']}.pdf is titled {title!r} but its card is {spec['title']!r}: "
        "the wrong document is filed under this card"
    )


@pytest.mark.parametrize("spec", RESOURCES, ids=SLUGS)
def test_pdf_has_a_plausible_length(spec):
    pages = len(re.findall(rb"/Type\s*/Page\b", _data(spec["slug"])))
    minimum = MIN_PAGES.get(spec["slug"], DEFAULT_MIN_PAGES)
    assert pages >= minimum, f"{spec['slug']}.pdf has {pages} pages; expected at least {minimum}"


def test_no_two_cards_share_a_file():
    digests = {}
    for slug in SLUGS:
        digests.setdefault(hashlib.md5(_data(slug)).hexdigest(), []).append(slug)
    shared = [slugs for slugs in digests.values() if len(slugs) > 1]
    assert not shared, f"identical files filed under different cards: {shared}"


# --------------------------------------------------------------------------------------------
# Content regressions. (document, why it matters) -> text that must / must not be present.
# --------------------------------------------------------------------------------------------
MUST_CONTAIN = {
    # Said liveness probes gate rollout traffic. Readiness probes do; liveness restarts containers.
    "docker-and-orchestration": ["readinessProbe", "taken out of the Service"],
    # Taught the preload bridge but never attached it, so window.api was undefined.
    "desktop-apps-electron": ["preload: path.join(__dirname", "window.api is undefined"],
    # Used `import` with a package.json lacking "type": "module", which fails as written.
    "nodejs-and-cli-tooling": ['"type": "module"'],
    # The Shiny app used a data frame it never created; renv was used without being installed.
    "r-and-data-viz": ["students <- data.frame", 'install.packages("renv")'],
    # The git-deploy recipe could not work as written (no remote, hook not executable, no sudo rule).
    "raspberry-pi-and-deployment": ["git remote add pi", "chmod +x", "NOPASSWD"],
    # Misattributed SOJIP's debounce: it autosaves the Lean Canvas, it does not debounce AI critique.
    "web-fundamentals": ["Lean Canvas uses to autosave"],
    # "Publishable package" was a single line of code.
    "python-and-packaging": ["TestPyPI", "src layout"],
    # The card promises Phase Rush; the guide must cover the features students actually use.
    "how-to-use-sojip": [
        "Phase Rush", "Resource Library", "Code Library", "notification bell",
        "only means it is finished", "How a gate moves you on",
    ],
}
MUST_NOT_CONTAIN = {
    "docker-and-orchestration": ["livenessProbe from the Deployment above is what makes a rollout safe"],
    "web-fundamentals": ["AI-mentor field critique"],
    "r-and-data-viz": ["FROM rocker/shiny:latest"],
    "raspberry-pi-and-deployment": ["slim # multi-arch", "slim   # multi-arch"],
    # Written before "send" existed: publishing alone no longer shows a note to anyone.
    "how-to-use-sojip": [
        "You only ever see what's been published",
        "A note sitting as a draft is invisible",
        "still arriving",
        "&amp;", "<b>", "<font",
    ],
}


def _text(slug: str) -> str:
    pypdf = pytest.importorskip("pypdf", reason="pip install pypdf to run the content checks")
    reader = pypdf.PdfReader(str(RESOURCE_DIR / f"{slug}.pdf"))
    return " ".join((page.extract_text() or "") for page in reader.pages).replace("\n", " ")


@pytest.mark.parametrize("slug", sorted(MUST_CONTAIN))
def test_document_keeps_its_corrections(slug):
    text = _text(slug)
    missing = [phrase for phrase in MUST_CONTAIN[slug] if phrase not in text]
    assert not missing, f"{slug}.pdf no longer says: {missing}"


@pytest.mark.parametrize("slug", sorted(MUST_NOT_CONTAIN))
def test_document_does_not_repeat_old_mistakes(slug):
    text = _text(slug)
    present = [phrase for phrase in MUST_NOT_CONTAIN[slug] if phrase in text]
    assert not present, f"{slug}.pdf again says something it should not: {present}"
