"""
Integration tests for the AI commit-review flow.

As of this change, POST .../development/review-commit no longer
blocks on the GitHub fetch or the AI call — it enqueues a Celery task
and returns a job id immediately; the result is fetched by polling
GET /ai/jobs/{job_id}.

Two things this file sets up that other AI-flow tests don't need:
- A real Fernet key for TOKEN_ENCRYPTION_KEY, since this is the one
  endpoint that actually calls decrypt_token() for real (other tests
  only ever write placeholder ciphertext that's never decrypted).
- A patched _fetch_commit_diff, so tests never make a real network
  call to GitHub.
"""
from unittest.mock import AsyncMock, patch

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import select

pytestmark = pytest.mark.integration

FAKE_DIFF = {
    "message": "Fix off-by-one in pagination",
    "files_changed": 1,
    "additions": 3,
    "deletions": 1,
    "diff": "--- a/paginate.py\n+++ b/paginate.py\n@@ -1,1 +1,1 @@\n-return items[:n]\n+return items[:n+1]\n",
}


@pytest.fixture(autouse=True)
def _real_token_encryption_key():
    """
    This file's tests are the only ones that actually decrypt a
    GitHub token, so give TOKEN_ENCRYPTION_KEY a real value for their
    duration and put back whatever was there before (nothing else
    currently relies on it being unset, but no reason to leave a
    cross-test side effect lying around).
    """
    from app.config import settings

    original = settings.token_encryption_key
    settings.token_encryption_key = Fernet.generate_key().decode()
    yield
    settings.token_encryption_key = original


async def _create_project_with_repo(auth_client, db_session) -> dict:
    from app.models.project import Project

    resp = await auth_client.post(
        "/api/v1/projects",
        json={"name": "Review Test Project", "description": "Test project"},
    )
    assert resp.status_code == 201, resp.text
    project = resp.json()

    # No API endpoint sets github_repo directly (it's normally set via
    # the scaffold/GitHub-linking flow) — set it directly on the same
    # rolled-back session the API is using.
    result = await db_session.execute(
        select(Project).where(Project.id == project["id"])
    )
    row = result.scalar_one()
    row.github_repo = "https://github.com/test-owner/test-repo"
    await db_session.flush()

    return project


async def _connect_github(auth_client, db_session, user_email: str = "alice@test.edu"):
    from app.core.token_crypto import encrypt_token
    from app.models.user import User

    result = await db_session.execute(select(User).where(User.email == user_email))
    user = result.scalar_one()
    user.github_username = "test-user"
    user.github_token_encrypted = encrypt_token("ghp_fake_token_for_tests")
    await db_session.flush()


async def test_review_commit_returns_job_id_immediately(auth_client, db_session):
    project = await _create_project_with_repo(auth_client, db_session)
    await _connect_github(auth_client, db_session)

    with patch(
        "app.api.v1.endpoints.development._fetch_commit_diff",
        new=AsyncMock(return_value=FAKE_DIFF),
    ):
        resp = await auth_client.post(
            f"/api/v1/projects/{project['id']}/development/review-commit",
            json={"sha": "abc123def456"},
        )
    assert resp.status_code == 202, resp.text
    body = resp.json()
    assert body["status"] == "pending"
    assert body["job_id"]


async def test_review_commit_job_completes(auth_client, db_session):
    project = await _create_project_with_repo(auth_client, db_session)
    await _connect_github(auth_client, db_session)

    with patch(
        "app.api.v1.endpoints.development._fetch_commit_diff",
        new=AsyncMock(return_value=FAKE_DIFF),
    ):
        submit = await auth_client.post(
            f"/api/v1/projects/{project['id']}/development/review-commit",
            json={"sha": "abc123def456"},
        )
        assert submit.status_code == 202, submit.text
        job_id = submit.json()["job_id"]

        poll = await auth_client.get(f"/api/v1/ai/jobs/{job_id}")

    assert poll.status_code == 200, poll.text
    poll_body = poll.json()
    assert poll_body["status"] == "done", poll_body
    result = poll_body["result"]
    assert result["commit_short_sha"] == "abc123d"
    assert result["passed"] is True  # conftest.py's mock_ai default
    assert result["reasoning"] == "Test default: approved."


async def test_review_commit_with_no_diff_skips_the_ai_call(auth_client, db_session):
    """An empty diff short-circuits to a fixed 'no diff' result without
    ever calling the AI."""
    project = await _create_project_with_repo(auth_client, db_session)
    await _connect_github(auth_client, db_session)

    empty_diff = {**FAKE_DIFF, "diff": ""}
    with patch(
        "app.api.v1.endpoints.development._fetch_commit_diff",
        new=AsyncMock(return_value=empty_diff),
    ):
        submit = await auth_client.post(
            f"/api/v1/projects/{project['id']}/development/review-commit",
            json={"sha": "abc123def456"},
        )
        job_id = submit.json()["job_id"]
        poll = await auth_client.get(f"/api/v1/ai/jobs/{job_id}")

    result = poll.json()["result"]
    assert result["passed"] is True
    assert result["reasoning"] == "No diff to review."
    assert result["model"] == ""


async def test_review_commit_without_linked_repo_is_rejected_before_any_job(
    auth_client,
):
    resp = await auth_client.post(
        "/api/v1/projects",
        json={"name": "No Repo Project", "description": "Test project"},
    )
    project = resp.json()

    review = await auth_client.post(
        f"/api/v1/projects/{project['id']}/development/review-commit",
        json={"sha": "abc123def456"},
    )
    assert review.status_code == 409
    assert "job_id" not in review.json()


async def test_review_commit_without_github_connected_is_rejected(
    auth_client, db_session
):
    project = await _create_project_with_repo(auth_client, db_session)
    # Deliberately do NOT call _connect_github.

    review = await auth_client.post(
        f"/api/v1/projects/{project['id']}/development/review-commit",
        json={"sha": "abc123def456"},
    )
    assert review.status_code == 400
    assert "job_id" not in review.json()
