# Resource Library documents

The Resource Library has ten PDF cards. Each links to `backend/static/resources/<slug>.pdf`:

| Card | File | Built by |
|---|---|---|
| How to Use SOJIP | `how-to-use-sojip.pdf` | `tools/user-guide/render.py` |
| Python & Packaging | `python-and-packaging.pdf` | `tools/resource-pdfs/build_python_packaging.py` |
| Web Fundamentals | `web-fundamentals.pdf` | `build_web_fundamentals.py` |
| APIs & Databases | `apis-and-databases.pdf` | `build_apis_databases.py` |
| React & Next.js | `react-and-nextjs.pdf` | `build_react_nextjs.py` |
| Docker & Orchestration | `docker-and-orchestration.pdf` | `build_docker_orchestration.py` |
| Node.js & CLI Tooling | `nodejs-and-cli-tooling.pdf` | `build_nodejs_cli.py` |
| Desktop Apps with Electron | `desktop-apps-electron.pdf` | `build_electron.py` |
| R & Data Visualization | `r-and-data-viz.pdf` | `build_r_dataviz.py` |
| Raspberry Pi & Real Deployment | `raspberry-pi-and-deployment.pdf` | `build_raspberry_pi.py` |

The generators are the source of truth. Editing a PDF by hand is lost on the next rebuild.

## Rebuild

```bash
pip install reportlab pillow pypdf      # once, on your machine (not in the containers)
make resource-pdfs                      # builds all ten into backend/static/resources, then audits layout
```

Build one: `python3 tools/resource-pdfs/build_electron.py`. Write somewhere else by setting
`SOJIP_PDF_OUT=/some/folder`.

`make resource-pdfs` ends with `audit_pdfs.py`, which reports a heading stranded at the foot of a
page or a page that is nearly empty. The build itself prints a note if a code line is too wide for
the page (it wraps it at a space; shorten it in the generator).

## Tests

`backend/tests/unit/test_resource_pdfs.py` checks that every card's file exists, is a real PDF, is
titled like its card, and is a plausible length. If `pypdf` is installed it also checks that the
specific mistakes found in these documents have not come back. It skips those checks, rather than
failing, when `pypdf` is absent.

## Keeping How to Use SOJIP true

The curriculum guides are about general technologies and rarely need to change. **The SOJIP guide
describes this product, so it goes out of date whenever the product changes.** When you change one of
these, update the matching section of `tools/user-guide/render.py`, then rebuild:

| If you change… | Update guide section |
|---|---|
| How gates decide, or what they check | 2 (How the Platform Works), 3 to 9 (phases), 16 (Quick Reference) |
| Advancing a project to the next phase | 2, 14 |
| The AI Mentor | 11 |
| The UI Workspace | 10 |
| Phase Rush (questions, scoring, where it is linked) | 12 |
| Resource Library, concept pages, Code Library | 13 |
| Teacher Notes: publishing, sending, notifications, the Students page | 14 |
| Levels and what each is for | 15 |
| Anything students are commonly confused by | 17 (FAQ) |

Screenshots in `tools/user-guide/diagrams/` (`shot_*.png`) are real captures of the running app. Retake
one whenever its screen changes visibly. `make_diagrams.py` redraws the four hand-drawn diagrams.

**Check every claim against the code before writing it.** Two earlier versions of this guide said
things about SOJIP that were not true (that a failed gate blocks a phase, and that publishing a
note shows it to students), and each was found only by reading the code afterwards.
