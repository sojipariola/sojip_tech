"""
Builds a Project Dossier — a portable, print-friendly summary of a
project's whole journey through SOJIP — as markdown ready for
app.services.pdf_service.render_markdown_to_pdf().

Deliberately just formats data that's already real: nothing here talks
to the AI Mentor or invents content. A dossier for a project that
hasn't reached a phase yet simply omits that section, rather than
padding it with placeholder text.
"""
from datetime import datetime

from app.models.artifact import Artifact
from app.models.deployment import Deployment
from app.models.gate_evaluation import GateEvaluation
from app.models.project import Project
from app.models.release import Release


def _fmt_date(dt: datetime | None) -> str:
    return dt.strftime("%B %-d, %Y") if dt else "unknown date"


def _lean_canvas_section(artifact: Artifact) -> str:
    data = artifact.data
    return (
        f"**Problem**\n\n{data.get('problem', '')}\n\n"
        f"**Solution**\n\n{data.get('solution', '')}\n\n"
        f"**Unique Value**\n\n{data.get('unique_value', '')}\n\n"
        f"**Unfair Advantage**\n\n{data.get('unfair_advantage', '')}\n"
    )


def _task_graph_section(artifact: Artifact) -> str:
    data = artifact.data
    tasks = data.get("tasks", [])
    total_estimate = sum(t.get("estimate_days", 0) for t in tasks)
    must_have = sum(1 for t in tasks if t.get("must_have"))
    done = sum(1 for t in tasks if t.get("status") == "done")

    lines = [
        f"**{len(tasks)} tasks**, {must_have} must-have, "
        f"{total_estimate} estimated days total, {done} completed.\n",
    ]
    if data.get("deadline"):
        lines.append(f"**Target deadline:** {data['deadline']}\n")
    lines.append("\n| Task | Estimate | Status | Must-have |")
    lines.append("|---|---|---|---|")
    for t in tasks:
        lines.append(
            f"| {t.get('name', '')} | {t.get('estimate_days', '?')}d | "
            f"{t.get('status', '?')} | {'Yes' if t.get('must_have') else 'No'} |"
        )
    return "\n".join(lines) + "\n"


def _system_diagram_section(artifact: Artifact) -> str:
    data = artifact.data
    nodes = data.get("nodes", [])
    edges = data.get("edges", [])

    lines = [f"**{len(nodes)} components**, {len(edges)} connections.\n"]
    lines.append("\n| Component | Kind | Tech Stack |")
    lines.append("|---|---|---|")
    for n in nodes:
        stack = ", ".join(n.get("tech_stack", []) or []) or "—"
        lines.append(f"| {n.get('label', '')} | {n.get('kind', '')} | {stack} |")

    if edges:
        lines.append("\n| Connection | Method | Auth | Rate-limited |")
        lines.append("|---|---|---|---|")
        node_labels = {n["id"]: n.get("label", n["id"]) for n in nodes}
        for e in edges:
            src = node_labels.get(e.get("source"), e.get("source"))
            dst = node_labels.get(e.get("target"), e.get("target"))
            method = e.get("method") or e.get("kind", "")
            lines.append(
                f"| {src} \u2192 {dst} | {method} | "
                f"{'Yes' if e.get('authenticated') else 'No'} | "
                f"{'Yes' if e.get('rate_limited') else 'No'} |"
            )
    return "\n".join(lines) + "\n"


def _retrospective_section(artifact: Artifact) -> str:
    content = artifact.data.get("content", {})
    return (
        f"**What surprised us**\n\n{content.get('surprise', '')}\n\n"
        f"**What we'd do differently**\n\n{content.get('differently', '')}\n\n"
        f"**The transferable lesson**\n\n{content.get('lesson', '')}\n"
    )


def _deployments_section(deployments: list[Deployment]) -> str:
    if not deployments:
        return "No deployments yet.\n"
    lines = ["| Version | Environment | Status | Health | Deployed |", "|---|---|---|---|---|"]
    for d in deployments:
        health = str(d.health_check_status) if d.health_check_status is not None else "—"
        lines.append(
            f"| {d.version_tag or '—'} | {d.environment} | {d.status} | "
            f"{health} | {_fmt_date(d.deployed_at)} |"
        )
    latest = deployments[0]
    if latest.url:
        lines.append(f"\n**Live URL:** {latest.url}")
    return "\n".join(lines) + "\n"


def _changelog_section(releases: list[Release]) -> str:
    if not releases:
        return "No releases yet.\n"
    lines = []
    for r in releases:
        lines.append(f"**{r.version_tag}** ({r.severity}) \u2014 {_fmt_date(r.created_at)}")
        lines.append(f"\n{r.changelog}\n")
    return "\n".join(lines)


def _gate_history_section(gates: list[GateEvaluation]) -> str:
    if not gates:
        return "No gate checks recorded yet.\n"
    lines = ["| Gate | Result | Date |", "|---|---|---|"]
    for g in gates:
        lines.append(
            f"| {g.gate} | {'Passed' if g.passed else 'Not yet'} | {_fmt_date(g.created_at)} |"
        )
    return "\n".join(lines) + "\n"


def build_dossier(
    project: Project,
    artifacts_by_kind: dict[str, Artifact],
    deployments: list[Deployment],
    releases: list[Release],
    gates: list[GateEvaluation],
) -> tuple[str, str, str, list[tuple[str, str]]]:
    """
    Returns (title, subtitle, body_markdown, sections) ready to pass
    straight into render_markdown_to_pdf().
    """
    title = project.name
    subtitle = (
        f"SOJIP Project Dossier \u2014 currently in the "
        f"{project.current_phase.capitalize()} phase \u2014 generated "
        f"{datetime.utcnow().strftime('%B %-d, %Y')}"
    )

    body = project.description or "_No description provided._"

    sections: list[tuple[str, str]] = []

    if "lean_canvas" in artifacts_by_kind:
        canvas = artifacts_by_kind["lean_canvas"]
        sections.append(("Idea \u2014 Lean Canvas", _lean_canvas_section(canvas)))
    if "task_graph" in artifacts_by_kind:
        plan = artifacts_by_kind["task_graph"]
        sections.append(("Plan \u2014 Task Graph", _task_graph_section(plan)))
    if "system_diagram" in artifacts_by_kind:
        blueprint = artifacts_by_kind["system_diagram"]
        sections.append(("Blueprint \u2014 System Diagram", _system_diagram_section(blueprint)))
    if project.github_repo:
        sections.append(("Scaffold", f"Repository: {project.github_repo}\n"))
    sections.append(("Deployment History", _deployments_section(deployments)))
    sections.append(("Release Changelog", _changelog_section(releases)))
    if "retrospective" in artifacts_by_kind:
        retro = artifacts_by_kind["retrospective"]
        sections.append(("Maintenance \u2014 Retrospective", _retrospective_section(retro)))
    sections.append(("Gate History", _gate_history_section(gates)))

    return title, subtitle, body, sections
