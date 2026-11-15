"""
Celery tasks that wrap AI Mentor calls.

Each task creates its OWN database session and imports its own
dependencies lazily, inside the function body. Two reasons:

1. This runs in a separate OS process from the API (the `worker`
   service), so it can never reuse the request's session — only
   plain, JSON-serializable data (ids as strings, plain text) crosses
   the process boundary via the message broker.
2. Importing the app's DB/model modules at Celery *startup* would mean
   a broken DB import breaks task discovery entirely; importing inside
   the task means that failure surfaces as one task's error instead.
"""
import asyncio
from uuid import UUID, uuid4

from app.workers.celery_app import celery_app


def _run_async(coro):
    """
    Run a coroutine to completion, whether or not this thread already
    has an event loop running.

    In production this task runs inside the `worker` container's
    `--pool=solo` process, which has no event loop of its own — plain
    `asyncio.run()` is fine there. But in tests, Celery's eager mode
    (see celery_app.py) runs `.delay()` synchronously INSIDE the
    request that enqueued it, sharing that request's event loop AND
    its DB connection (see get_task_session_factory) — so the
    coroutine must run on that SAME loop, not a new one: a connection
    is tied to the loop it was opened on, and driving it from a second
    loop (e.g. one spun up in a separate thread) fails with asyncpg
    errors like "another operation is in progress". nest_asyncio lets
    a loop that's already running accept one more nested
    run_until_complete() rather than refusing to nest at all.
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    else:
        import nest_asyncio

        nest_asyncio.apply(loop)
        return loop.run_until_complete(coro)


@celery_app.task(bind=True, name="ai.critique_field")
def critique_field_task(
    self,
    *,
    tenant_id: str,
    project_id: str,
    artifact_id: str,
    field_path: str,
    field_prompt: str,
    field_value: str,
) -> dict:
    """
    Run the AI critique for one field and persist it as a Remark.

    Returns a plain dict shaped like RemarkRead — the polling endpoint
    hands this straight back to the frontend as the job's `result`.
    """
    return _run_async(
        _critique_field_async(
            tenant_id=tenant_id,
            project_id=project_id,
            artifact_id=artifact_id,
            field_path=field_path,
            field_prompt=field_prompt,
            field_value=field_value,
        )
    )


async def _critique_field_async(
    *,
    tenant_id: str,
    project_id: str,
    artifact_id: str,
    field_path: str,
    field_prompt: str,
    field_value: str,
) -> dict:
    from app.core.database import get_task_session_factory
    from app.models.remark import KIND_CRITIQUE, ROLE_AI, Remark
    from app.services.ai_service import get_ai_service

    ai = get_ai_service()
    critique = await ai.critique_field(
        field_name=field_path,
        field_prompt=field_prompt,
        field_value=field_value,
    )
    # critique_field() already catches AIServiceError internally and
    # returns a safe {"severity": "info", "body": "...unavailable..."}
    # fallback rather than raising — so this task "succeeding" with a
    # fallback body is expected, normal behavior, not a bug to chase.
    body = critique.get("body") or "No critique returned."
    severity = critique.get("severity", "info")
    if severity != "info":
        body = f"[{severity}] {body}"

    session_factory = get_task_session_factory()
    async with session_factory() as db:
        remark = Remark(
            tenant_id=UUID(tenant_id),
            project_id=UUID(project_id),
            artifact_id=UUID(artifact_id),
            author_id=None,
            field_path=field_path,
            body=body,
            author_role=ROLE_AI,
            kind=KIND_CRITIQUE,
        )
        db.add(remark)
        await db.commit()
        await db.refresh(remark)

        return {
            "id": str(remark.id),
            "project_id": str(remark.project_id),
            "artifact_id": str(remark.artifact_id),
            "author_id": None,
            "field_path": remark.field_path,
            "body": remark.body,
            "author_role": remark.author_role,
            "kind": remark.kind,
            "created_at": remark.created_at.isoformat(),
        }


@celery_app.task(bind=True, name="ai.critique_retrospective")
def critique_retrospective_task(self, *, tenant_id: str, artifact_id: str) -> dict:
    """
    Run the AI critique for a Maintenance-phase retrospective and
    persist it back onto the artifact's own `data` JSON (this artifact
    type stores its critique inline, unlike field critiques which get
    their own Remark row).

    Note this one does NOT catch AIServiceError — chat_json() (unlike
    critique_field()) raises rather than returning a safe fallback, so
    a genuine AI failure here becomes a Celery task FAILURE, which the
    generic /ai/jobs/{id} endpoint already reports as
    {"status": "error", ...} — no special handling needed.
    """
    return _run_async(_critique_retrospective_async(tenant_id=tenant_id, artifact_id=artifact_id))


async def _critique_retrospective_async(*, tenant_id: str, artifact_id: str) -> dict:
    from datetime import UTC, datetime
    from pathlib import Path

    from app.core.database import get_task_session_factory
    from app.models.artifact import Artifact
    from app.schemas.retrospective import RetrospectiveDocument
    from app.services.ai_service import get_ai_service

    prompt_path = (
        Path(__file__).resolve().parent.parent / "prompts" / "retrospective_critique.txt"
    )
    system_prompt = prompt_path.read_text(encoding="utf-8").strip()

    session_factory = get_task_session_factory()
    async with session_factory() as db:
        artifact = await db.get(Artifact, UUID(artifact_id))
        if artifact is None or str(artifact.tenant_id) != tenant_id:
            raise ValueError(f"Artifact {artifact_id} not found for tenant {tenant_id}")

        doc = RetrospectiveDocument.model_validate(artifact.data or {})
        user_message = (
            "Student's retrospective:\n\n"
            "WHAT SURPRISED YOU:\n" + doc.content.surprise + "\n\n"
            "WHAT WOULD YOU DO DIFFERENTLY:\n" + doc.content.differently + "\n\n"
            "BIGGEST LESSON:\n" + doc.content.lesson + "\n"
        )

        ai = get_ai_service()
        result = await ai.chat_json(
            system_prompt=system_prompt,
            user_message=user_message,
            timeout=180.0,
        )

        passed = bool(result.get("passed", True))
        severity = str(result.get("severity", "info"))
        concern = result.get("concern")
        reasoning = str(result.get("reasoning", ""))

        doc.ai_critique = (concern or "") + (" | " if concern else "") + reasoning
        doc.ai_passed = passed
        doc.submitted_at = datetime.now(UTC)
        artifact.data = doc.model_dump(mode="json")
        await db.commit()

        return {
            "passed": passed,
            "severity": severity,
            "concern": concern,
            "reasoning": reasoning,
            "model": ai.model,
        }


@celery_app.task(bind=True, name="ai.review_commit")
def review_commit_task(
    self,
    *,
    tenant_id: str,
    user_id: str,
    role: str,
    skill_tier: str,
    project_id: str,
    github_token_encrypted: str,
    owner: str,
    repo: str,
    sha: str,
) -> dict:
    """
    Fetch a commit's diff from GitHub, cross-reference the project's
    Blueprint, run the AI code review, and persist a Remark.

    Takes the ENCRYPTED GitHub token, never a decrypted one — task
    arguments are serialized through Redis and sit there until
    result_expires, and a decrypted secret has no business passing
    through that store even briefly. Decrypt happens here, right
    before use, with the shortest plaintext lifetime the task allows.

    Same non-catching behavior as the retrospective task: chat_json()
    raises on failure rather than returning a fallback, so a real AI
    failure surfaces as a Celery FAILURE — already handled generically
    by GET /ai/jobs/{id}.
    """
    return _run_async(
        _review_commit_async(
            tenant_id=tenant_id,
            user_id=user_id,
            role=role,
            skill_tier=skill_tier,
            project_id=project_id,
            github_token_encrypted=github_token_encrypted,
            owner=owner,
            repo=repo,
            sha=sha,
        )
    )


async def _review_commit_async(
    *,
    tenant_id: str,
    user_id: str,
    role: str,
    skill_tier: str,
    project_id: str,
    github_token_encrypted: str,
    owner: str,
    repo: str,
    sha: str,
) -> dict:
    from datetime import UTC, datetime
    from pathlib import Path

    from app.api.v1.endpoints.development import (
        _build_blueprint_context,
        _fetch_commit_diff,
    )
    from app.core.database import get_task_session_factory
    from app.core.tenant_context import TenantContext
    from app.core.token_crypto import decrypt_token
    from app.models.remark import KIND_CRITIQUE, ROLE_AI, Remark
    from app.repositories.artifact import ArtifactRepository
    from app.services.ai_service import get_ai_service

    tenant_uuid = UUID(tenant_id)
    project_uuid = UUID(project_id)
    ctx = TenantContext(
        tenant_id=tenant_uuid, user_id=UUID(user_id), role=role, skill_tier=skill_tier
    )

    token = decrypt_token(github_token_encrypted)
    commit_data = await _fetch_commit_diff(token, owner, repo, sha)

    review_id = str(uuid4())
    now = datetime.now(UTC).isoformat()

    if not commit_data["diff"]:
        return {
            "id": review_id,
            "commit_sha": sha,
            "commit_short_sha": sha[:7],
            "passed": True,
            "severity": "info",
            "concern": None,
            "reasoning": "No diff to review.",
            "model": "",
            "created_at": now,
        }

    blueprint_ctx = await _build_blueprint_context(project_uuid, ctx)

    prompt_path = Path(__file__).resolve().parent.parent / "prompts" / "code_review.txt"
    system_prompt = prompt_path.read_text(encoding="utf-8").strip()
    user_message = (
        "Commit message: " + commit_data["message"] + "\n\n"
        "Files changed: " + str(commit_data["files_changed"])
        + " (+" + str(commit_data["additions"])
        + " / -" + str(commit_data["deletions"]) + ")\n\n"
        "Blueprint:\n" + blueprint_ctx + "\n\n"
        "Diff:\n" + commit_data["diff"]
    )

    ai = get_ai_service()
    result = await ai.chat_json(
        max_tokens=2048,  # long output (plan / code / diagram text)
        system_prompt=system_prompt,
        user_message=user_message,
        timeout=180.0,
    )

    passed = bool(result.get("passed", True))
    severity = str(result.get("severity", "info"))
    concern = result.get("concern")
    reasoning = str(result.get("reasoning", ""))

    session_factory = get_task_session_factory()
    async with session_factory() as db:
        artifact_repo = ArtifactRepository(db, ctx)
        artifact = await artifact_repo.get_current(project_uuid, "system_diagram")
        if artifact is not None:
            body_parts = []
            if concern:
                body_parts.append(concern)
            if reasoning:
                body_parts.append(reasoning)
            body = " | ".join(body_parts) if body_parts else "Code review."

            remark = Remark(
                tenant_id=tenant_uuid,
                project_id=project_uuid,
                artifact_id=artifact.id,
                author_id=None,
                field_path="commit:" + sha[:7],
                body=body[:2000],
                author_role=ROLE_AI,
                kind=KIND_CRITIQUE,
            )
            db.add(remark)
            await db.commit()

    return {
        "id": review_id,
        "commit_sha": sha,
        "commit_short_sha": sha[:7],
        "passed": passed,
        "severity": severity,
        "concern": concern,
        "reasoning": reasoning,
        "model": ai.model,
        "created_at": now,
    }


@celery_app.task(bind=True, name="ai.propose_tasks")
def propose_tasks_task(
    self,
    *,
    tenant_id: str,
    user_id: str,
    role: str,
    skill_tier: str,
    project_id: str,
) -> dict:
    """
    Read the project's Lean Canvas and ask the AI for a starter task
    list. Nothing is persisted here (same as the original synchronous
    endpoint) — the client reviews the proposal and accepts tasks via
    a separate endpoint.
    """
    return _run_async(
        _propose_tasks_async(
            tenant_id=tenant_id,
            user_id=user_id,
            role=role,
            skill_tier=skill_tier,
            project_id=project_id,
        )
    )


async def _propose_tasks_async(
    *, tenant_id: str, user_id: str, role: str, skill_tier: str, project_id: str
) -> dict:
    from pathlib import Path

    from app.core.database import get_task_session_factory
    from app.core.tenant_context import TenantContext
    from app.models.project import Project
    from app.repositories.artifact import ArtifactRepository
    from app.services.ai_service import get_ai_service

    tenant_uuid = UUID(tenant_id)
    project_uuid = UUID(project_id)
    ctx = TenantContext(
        tenant_id=tenant_uuid, user_id=UUID(user_id), role=role, skill_tier=skill_tier
    )

    # Read everything needed while the session is open, build the
    # prompt, then close it before the (potentially ~2-minute) AI call
    # — no reason to hold a DB connection open for that long.
    session_factory = get_task_session_factory()
    async with session_factory() as db:
        project = await db.get(Project, project_uuid)
        if project is None or project.tenant_id != tenant_uuid:
            raise ValueError(f"Project {project_id} not found for tenant {tenant_id}")

        artifact_repo = ArtifactRepository(db, ctx)
        artifact = await artifact_repo.get_current(project_uuid, "lean_canvas")
        if artifact is None or not artifact.data:
            # Foreseeable and already checked synchronously by the
            # endpoint before enqueueing — reaching this means the
            # canvas was cleared in the moment between submit and
            # execution. Rare, but handled rather than assumed away.
            raise ValueError("Complete the Lean Canvas before asking the AI to plan.")

        canvas = artifact.data
        user_message = (
            f"Project: {project.name}\n"
            f"Description: {project.description or '(none)'}\n\n"
            f"Lean Canvas:\n"
            f"- Problem: {canvas.get('problem', '')}\n"
            f"- Solution: {canvas.get('solution', '')}\n"
            f"- Unique Value: {canvas.get('unique_value', '')}\n"
            f"- Unfair Advantage: {canvas.get('unfair_advantage', '')}\n"
        )

    prompt_path = Path(__file__).resolve().parent.parent / "prompts" / "plan_planner.txt"
    system_prompt = prompt_path.read_text(encoding="utf-8").strip()

    ai = get_ai_service()
    result = await ai.chat_json(
        max_tokens=2048,  # long output (plan / code / diagram text)
        system_prompt=system_prompt,
        user_message=user_message,
        timeout=180.0,
    )

    raw_tasks = result.get("tasks", [])
    reasoning = result.get("reasoning", "")

    if not isinstance(raw_tasks, list):
        raise ValueError("AI returned malformed tasks")

    proposed = []
    for t in raw_tasks[:8]:
        if not isinstance(t, dict):
            continue
        name = str(t.get("name", "")).strip()
        if len(name) < 2:
            continue
        days = t.get("estimate_days", 1)
        try:
            days = int(days)
        except (ValueError, TypeError):
            days = 1
        days = max(1, min(days, 180))

        proposed.append({
            "id": str(uuid4()),
            "name": name[:200],
            "description": (t.get("description") or None),
            "estimate_days": days,
            "dependencies": [],
            "must_have": bool(t.get("must_have", False)),
        })

    if not proposed:
        raise ValueError("AI returned no usable tasks")

    return {"tasks": proposed, "reasoning": reasoning, "model": ai.model}


@celery_app.task(bind=True, name="ai.critique_blueprint")
def critique_blueprint_task(
    self, *, tenant_id: str, user_id: str, role: str, skill_tier: str, project_id: str
) -> dict:
    """
    Read the Blueprint system diagram and ask the AI to critique it as
    an architect would. Nothing is persisted — same as the original
    synchronous endpoint, this is advisory-only, returned straight to
    the client.
    """
    return _run_async(
        _critique_blueprint_async(
            tenant_id=tenant_id,
            user_id=user_id,
            role=role,
            skill_tier=skill_tier,
            project_id=project_id,
        )
    )


async def _critique_blueprint_async(
    *, tenant_id: str, user_id: str, role: str, skill_tier: str, project_id: str
) -> dict:
    from app.core.database import get_task_session_factory
    from app.core.tenant_context import TenantContext
    from app.repositories.artifact import ArtifactRepository
    from app.schemas.blueprint import SystemDiagram
    from app.services.ai_service import get_ai_service

    tenant_uuid = UUID(tenant_id)
    project_uuid = UUID(project_id)
    ctx = TenantContext(
        tenant_id=tenant_uuid, user_id=UUID(user_id), role=role, skill_tier=skill_tier
    )

    session_factory = get_task_session_factory()
    async with session_factory() as db:
        artifact_repo = ArtifactRepository(db, ctx)
        artifact = await artifact_repo.get_current(project_uuid, "system_diagram")
        if artifact is None:
            raise ValueError("No Blueprint diagram found")

        diagram = SystemDiagram.model_validate(artifact.data or {})
        if not diagram.nodes:
            # Foreseeable and already checked synchronously by the
            # endpoint before enqueueing — reaching this means the
            # diagram was cleared in the moment between submit and
            # execution. Rare, but handled rather than assumed away.
            raise ValueError("Add at least one node before asking the AI.")

        node_lines = []
        for n in diagram.nodes:
            tech = ", ".join(n.tech_stack) if n.tech_stack else "(no tech stack)"
            node_lines.append(f"- [{n.kind}] {n.label} — {tech}")

        edge_lines = []
        for e in diagram.edges:
            src = next((n.label for n in diagram.nodes if n.id == e.source), e.source)
            dst = next((n.label for n in diagram.nodes if n.id == e.target), e.target)
            method_path = ""
            if e.method or e.path:
                method_path = f" ({e.method or '?'} {e.path or '?'})"
            edge_lines.append(f"- {src} → {dst}{method_path}")

        user_message = (
            "System diagram submitted by the student:\n\n"
            "Nodes:\n" + ("\n".join(node_lines) or "(none)") + "\n\n"
            "Edges:\n" + ("\n".join(edge_lines) or "(none)") + "\n"
        )

    system_prompt = (
        "You are a senior software architect reviewing a student's "
        "system diagram. In 3–5 sentences, name the single biggest "
        "architectural concern. Then list 1–3 specific questions the "
        "student should be able to answer. Be concrete, not generic. "
        "Return plain prose, not JSON. /no_think"
    )

    ai = get_ai_service()
    text = await ai.chat(
        max_tokens=2048,  # long output (plan / code / diagram text)
        system_prompt=system_prompt,
        user_message=user_message,
        timeout=120.0,
    )

    return {"critique": text.strip(), "model": ai.model}


@celery_app.task(bind=True, name="ai.gate_tip")
def gate_tip_task(self, *, system_prompt: str, user_message: str) -> dict:
    """
    A short, purely decorative one-sentence tip shown alongside a gate
    result whose pass/fail never depends on it (scaffold/development/
    maintenance gates, which are hard-blocked "coming soon" placeholders
    regardless of what this says).

    Deliberately swallows AIServiceError and returns tip=None rather
    than letting it become a job FAILURE — the original synchronous
    endpoints already treated "AI unavailable" as "silently show no
    tip", not an error, and polling should preserve that exact
    behavior rather than surfacing a new error state for something
    that was never treated as one.
    """
    return _run_async(
        _gate_tip_async(system_prompt=system_prompt, user_message=user_message)
    )


async def _gate_tip_async(*, system_prompt: str, user_message: str) -> dict:
    from app.services.ai_service import AIServiceError, get_ai_service

    ai = get_ai_service()
    try:
        tip = await ai.chat(system_prompt=system_prompt, user_message=user_message)
    except AIServiceError:
        tip = None
    return {"tip": tip}


@celery_app.task(bind=True, name="ai.check_gate")
def check_gate_task(
    self,
    *,
    tenant_id: str,
    user_id: str,
    role: str,
    skill_tier: str,
    project_id: str,
    gate: str,
) -> dict:
    """
    Run an advisory gate check (idea / plan / blueprint) with the AI
    enabled and return the finished GateCheckResult as a dict.

    This calls the very same _compute_*_gate function the endpoint
    uses, so the endpoint and the worker can never disagree about what
    a gate means. It rebuilds the caller's TenantContext from the real
    user, so load_project_or_404's owner-or-staff check is applied again
    here — the task assumes no extra privilege.

    Read-only: it never changes a project's phase or any artifact.
    AIServiceError is already turned into the gate's usual "AI
    unavailable" fallback inside the compute functions, so a model
    outage still yields a normal result rather than a FAILURE.
    """
    return _run_async(
        _check_gate_async(
            tenant_id=tenant_id,
            user_id=user_id,
            role=role,
            skill_tier=skill_tier,
            project_id=project_id,
            gate=gate,
        )
    )


async def _check_gate_async(
    *, tenant_id: str, user_id: str, role: str, skill_tier: str, project_id: str, gate: str
) -> dict:
    # Lazy import: gates.py imports this module at load time (for
    # check_gate_task), so importing it at the top here would be circular.
    from app.api.v1.endpoints import gates as gates_mod
    from app.core.database import get_task_session_factory
    from app.core.tenant_context import TenantContext

    compute = {
        "idea": gates_mod._compute_idea_gate,
        "plan": gates_mod._compute_plan_gate,
        "blueprint": gates_mod._compute_blueprint_gate,
    }.get(gate)
    if compute is None:
        raise ValueError(f"Gate '{gate}' has no AI-assisted check")

    ctx = TenantContext(
        tenant_id=UUID(tenant_id), user_id=UUID(user_id), role=role, skill_tier=skill_tier
    )
    session_factory = get_task_session_factory()
    async with session_factory() as db:
        result = await compute(UUID(project_id), ctx, db, defer_ai=False)
    return result.model_dump()
