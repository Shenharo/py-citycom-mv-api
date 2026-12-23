"""Nothing a response carries may reach the log, and a saved token is private."""

import asyncio
import os
import stat
import sys

import pytest
from loguru import logger

from citycom_mv_api import data, login
from citycom_mv_api.const import LOGIN_URL, USER_INFO_URL, VERIFY_2FA_URL
from citycom_mv_api.models.jwt import JWT


class FakeResponse:
    status = 200
    reason = "OK"

    def __init__(self, body):
        self._body = body

    async def json(self, content_type=None):
        return self._body


class FakeSession:
    def __init__(self, responses):
        self.responses = responses

    async def post(self, url, **kwargs):
        return FakeResponse(self.responses[url])

    async def get(self, url, **kwargs):
        return FakeResponse(self.responses[url])


@pytest.fixture
def log():
    lines = []
    handler = logger.add(lines.append, level="TRACE")
    yield lines
    logger.remove(handler)


def test_login_and_customer_values_are_not_logged(log):
    session = FakeSession(
        {
            LOGIN_URL: {"pendingToken": "SECRET-pending", "channel": "email", "maskedContact": "SECRET-contact"},
            VERIFY_2FA_URL: {"token": {"access_token": "SECRET-access", "expires": "2030-01-01T00:00:00+02:00"}},
            USER_INFO_URL: {"fullName": "SECRET-name", "phoneNumber": "SECRET-phone"},
        }
    )

    async def flow():
        challenge = await login.start_login(session, "user", "SECRET-password", "email")
        token = await login.verify_2fa_code(session, challenge.pending_token, "1234")
        return await data.get_customer(session, token)

    assert asyncio.run(flow()).full_name == "SECRET-name"
    text = "".join(log)
    assert "pendingToken" in text  # field names are still there to debug with
    assert "SECRET" not in text


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions")
def test_a_saved_token_is_readable_only_by_its_owner(tmp_path):
    path = tmp_path / "token.json"
    path.write_text("old")
    os.chmod(path, 0o644)
    asyncio.run(login.save_token_to_file(JWT(access_token="a", expires="2030-01-01T00:00:00+02:00"), str(path)))
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert asyncio.run(login.load_token_from_file(str(path))).access_token == "a"
