"""The suite must never be able to touch real data.

It once ran against a developer's seeded dev database (the dev container sets
DATABASE_URL to it) and committed stray rows into it. tests/conftest.py now
forces a dedicated database; these tests pin that so it can't quietly regress.
"""
from sqlalchemy.engine import make_url

import app.core.database as db_module
from app.config import settings


def test_the_suite_only_ever_talks_to_a_database_named_for_testing():
    assert make_url(settings.database_url).database.endswith("_test")
    assert db_module.engine.url.database.endswith("_test"), "the engine the tests use must be the test one"


def test_the_suite_runs_in_the_test_environment():
    assert settings.environment == "test"


def test_the_suite_uses_its_own_redis_database_not_the_dev_apps():
    """Tests create and clear sign-in throttling counters; they must not do that
    in the database a running dev app is using (0)."""
    assert settings.redis_url.rstrip("/").endswith("/15")
