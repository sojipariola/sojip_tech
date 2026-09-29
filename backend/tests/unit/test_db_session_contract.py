"""
The transaction contract of `get_db`.

`get_db` once just closed its session, which silently discarded every
write: POST /auth/register returned 201 and saved nothing, and the
password-reset flow issued a link and changed no password. The
integration tests could not see it, because their fixtures replace
`get_db` with one shared session. So the contract is pinned here,
against the real dependency, with a stand-in session.
"""
from unittest.mock import patch

import pytest

from app.core.database import get_db


class _RecordingSession:
    def __init__(self):
        self.committed = False
        self.rolled_back = False

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def commit(self):
        self.committed = True

    async def rollback(self):
        self.rolled_back = True


async def test_get_db_commits_when_the_request_succeeds():
    session = _RecordingSession()
    with patch("app.core.database.AsyncSessionLocal", return_value=session):
        gen = get_db()
        await gen.__anext__()               # the endpoint runs here
        with pytest.raises(StopAsyncIteration):
            await gen.__anext__()           # request finished normally

    assert session.committed, "writes made during a successful request must be committed"
    assert not session.rolled_back


async def test_get_db_rolls_back_when_the_request_fails():
    session = _RecordingSession()
    with patch("app.core.database.AsyncSessionLocal", return_value=session):
        gen = get_db()
        await gen.__anext__()
        with pytest.raises(ValueError):
            await gen.athrow(ValueError("endpoint blew up"))

    assert session.rolled_back, "a failed request must not leave partial writes behind"
    assert not session.committed
