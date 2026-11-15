"""
Integration tests for the Concept explanation library and the Code
Snippets library — both platform-wide reference content backed by
compiled JSON, readable by any authenticated user regardless of tenant.
"""
import pytest

pytestmark = pytest.mark.integration


async def test_list_concepts_requires_auth(client):
    resp = await client.get("/api/v1/concepts")
    assert resp.status_code in (401, 403)


async def test_list_concepts_returns_all_topics(auth_client):
    resp = await auth_client.get("/api/v1/concepts")
    assert resp.status_code == 200, resp.text
    concepts = resp.json()
    assert len(concepts) == 42
    slugs = {c["slug"] for c in concepts}
    assert "js-react" in slugs
    assert "py-numpy" in slugs
    # every concept has a category (used by the Resource Library to group cards)
    assert all(c["category"] for c in concepts)


async def test_data_science_category_has_multiple_topics(auth_client):
    resp = await auth_client.get("/api/v1/concepts")
    data_science = [c for c in resp.json() if c["category"] == "Data Science"]
    assert len(data_science) >= 10
    slugs = {c["slug"] for c in data_science}
    assert "py-numpy" in slugs
    assert "py-scikit-learn" in slugs


async def test_get_concept_detail_has_real_content(auth_client):
    resp = await auth_client.get("/api/v1/concepts/js-react")
    assert resp.status_code == 200, resp.text
    concept = resp.json()
    assert concept["title"] == "JavaScript + React"
    assert len(concept["objectives"]) > 0
    assert len(concept["concepts"]) > 0
    assert len(concept["sessions"]) > 0
    assert concept["sessions"][0]["note"]  # real prose, not empty


async def test_get_unknown_concept_404s(auth_client):
    resp = await auth_client.get("/api/v1/concepts/not-a-real-topic")
    assert resp.status_code == 404


async def test_list_snippet_groups(auth_client):
    resp = await auth_client.get("/api/v1/code-snippets")
    assert resp.status_code == 200, resp.text
    groups = resp.json()
    assert len(groups) == 42
    assert all(g["snippet_count"] > 0 for g in groups)


async def test_get_snippet_group_detail_has_real_code(auth_client):
    resp = await auth_client.get("/api/v1/code-snippets/py-numpy")
    assert resp.status_code == 200, resp.text
    group = resp.json()
    assert group["title"] == "Python + NumPy"
    assert group["category"] == "Data Science"
    assert len(group["snippets"]) > 0
    assert "np." in group["snippets"][0]["code"]
    assert group["project_solution"] is not None
    assert len(group["project_solution"]["code"]) > 0


async def test_snippet_groups_never_include_pitfall_code(auth_client):
    """
    The library is explicitly for code to copy and use — pitfall code
    (deliberately wrong, illustrative-only) must never appear in it.
    """
    resp = await auth_client.get("/api/v1/code-snippets/js-react")
    group = resp.json()
    all_code = " ".join(s["code"] for s in group["snippets"])
    if group["project_solution"]:
        all_code += group["project_solution"]["code"]
    # a known pitfall-only marker from js-react's PITFALL_CODE
    assert "still the OLD value" not in all_code
