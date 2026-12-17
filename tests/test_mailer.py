import io
import json
import urllib.error

import pytest

from ci import mailer

CONFIG = {"GMAIL_SENDER": "sender@gmail.com", "GMAIL_CLIENT_ID": "cid.apps.googleusercontent.com",
          "GMAIL_CLIENT_SECRET": "secret", "GMAIL_REFRESH_TOKEN": "1//token"}


class FakeResponse(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): pass


def http_error(status, body):
    return urllib.error.HTTPError("url", status, "err", {}, io.BytesIO(json.dumps(body).encode()))


@pytest.fixture(autouse=True)
def reset_cache():
    mailer._token_cache.update(value=None, expires=0.0, key=None)


def test_sends_with_gmail_api(monkeypatch):
    calls = []

    def fake_urlopen(req, timeout):
        calls.append(req)
        if req.full_url == mailer.TOKEN_URL:
            return FakeResponse(b'{"access_token": "abc", "expires_in": 3600}')
        return FakeResponse(b'{"id": "msg1"}')
    monkeypatch.setattr(mailer.urllib.request, "urlopen", fake_urlopen)

    assert mailer.send_otp_email(CONFIG, "user@example.com", "123456", 5) is True
    assert calls[1].full_url == mailer.SEND_URL
    assert calls[1].headers["Authorization"] == "Bearer abc"
    mailer.send_otp_email(CONFIG, "user@example.com", "654321", 5)
    assert len(calls) == 3  # access token reused, not fetched again


def test_expired_token_gives_clear_reason(monkeypatch):
    def fake_urlopen(req, timeout):
        raise http_error(400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."})
    monkeypatch.setattr(mailer.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(mailer.MailError, match="setup_gmail.py"):
        mailer.send_otp_email(CONFIG, "user@example.com", "123456", 5)


def test_gmail_api_disabled_gives_clear_reason(monkeypatch):
    def fake_urlopen(req, timeout):
        if req.full_url == mailer.TOKEN_URL:
            return FakeResponse(b'{"access_token": "abc"}')
        raise http_error(403, {"error": {"code": 403, "message": "Gmail API has not been used",
                                         "errors": [{"reason": "accessNotConfigured"}]}})
    monkeypatch.setattr(mailer.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(mailer.MailError, match="Enable it"):
        mailer.send_otp_email(CONFIG, "user@example.com", "123456", 5)


def test_pasted_values_are_cleaned():
    assert mailer.clean(' "1//0abc"\n') == "1//0abc"


def test_dev_mode_locally_but_error_on_render(monkeypatch, capsys):
    monkeypatch.delenv("RENDER", raising=False)
    assert mailer.send_otp_email({}, "user@example.com", "123456", 5) is False
    assert "123456" in capsys.readouterr().out
    monkeypatch.setenv("RENDER", "true")
    with pytest.raises(mailer.MailError, match="missing on the server"):
        mailer.send_otp_email({}, "user@example.com", "123456", 5)


def test_failed_email_shows_message_on_login(app, monkeypatch):
    from ci import auth

    def fail(*a, **k):
        raise mailer.MailError("invalid_grant: test")
    monkeypatch.setattr(auth, "send_otp_email", fail)
    client = app.test_client()
    client.get("/register")
    with client.session_transaction() as s:
        token = s.get("csrf")
    r = client.post("/register", data={"csrf": token, "full_name": "A", "email": "a@example.com"})
    assert b"could not send the code email" in r.data
