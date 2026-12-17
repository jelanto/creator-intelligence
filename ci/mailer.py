"""Sends the OTP emails through the Gmail API over HTTPS.

The same method is used on a laptop and on Render (Render's free plan blocks SMTP ports,
but HTTPS works everywhere). It needs four settings, all created by `py setup_gmail.py`:

    GMAIL_SENDER          the Gmail address that sends the codes
    GMAIL_CLIENT_ID       OAuth client (Desktop app) from Google Cloud
    GMAIL_CLIENT_SECRET
    GMAIL_REFRESH_TOKEN   long-lived token that lets the app send as GMAIL_SENDER

During local development with no Gmail settings, the code is printed in the terminal instead.
On Render (where the RENDER variable is set) missing settings are an error, never a silent skip.
"""
import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from email.message import EmailMessage
from email.utils import formataddr

TOKEN_URL = "https://oauth2.googleapis.com/token"
SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
REQUIRED = ("GMAIL_SENDER", "GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN")

# Plain-English explanations for the errors Google returns.
GOOGLE_ERRORS = {
    "invalid_grant": "The refresh token was rejected (expired, revoked, or made with a different OAuth "
                     "client). Run 'py setup_gmail.py' again and copy the new values to Render.",
    "invalid_client": "GMAIL_CLIENT_ID or GMAIL_CLIENT_SECRET is wrong. Copy them again from the "
                      "client JSON file, with no quotes or spaces.",
    "unauthorized_client": "The refresh token belongs to a different OAuth client than GMAIL_CLIENT_ID. "
                           "Run 'py setup_gmail.py' again.",
    "accessNotConfigured": "The Gmail API is not enabled in this Google Cloud project. Enable it under "
                           "APIs & Services > Library > Gmail API.",
    "insufficientPermissions": "The token does not have permission to send mail. Run 'py setup_gmail.py' "
                               "again and tick the 'Send email' permission.",
}


class MailError(Exception):
    """Raised when the code email could not be sent. The message says how to fix it."""


def clean(value):
    """Trim spaces, line breaks and quotes that often sneak in when values are pasted."""
    return (value or "").strip().strip('"').strip("'").strip()


def settings(config):
    return {key: clean(config.get(key)) for key in REQUIRED}


def is_configured(config):
    return all(settings(config).values())


def _explain(status, body):
    try:
        data = json.loads(body)
    except ValueError:
        return f"HTTP {status}: {body[:300]}"
    err = data.get("error")
    if isinstance(err, dict):  # Gmail API style: {"error": {"code", "message", "errors": [{"reason"}]}}
        reasons = [e.get("reason", "") for e in err.get("errors", [])] + [err.get("status", "")]
        for reason in reasons:
            if reason in GOOGLE_ERRORS:
                return f"{reason}: {GOOGLE_ERRORS[reason]}"
        return f"HTTP {status}: {err.get('message', body[:300])}"
    if err in GOOGLE_ERRORS:  # OAuth token style: {"error": "invalid_grant", "error_description": ...}
        return f"{err}: {GOOGLE_ERRORS[err]}"
    return f"HTTP {status}: {err} {data.get('error_description', '')}".strip()


def _request(url, data, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raise MailError(_explain(e.code, e.read().decode(errors="replace"))) from None
    except urllib.error.URLError as e:
        raise MailError(f"Could not reach Google ({e.reason}). Check the internet connection.") from None


_token_cache = {"value": None, "expires": 0.0, "key": None}


def access_token(config):
    """Swap the refresh token for a short-lived access token (cached until shortly before it expires)."""
    s = settings(config)
    if _token_cache["key"] == s["GMAIL_REFRESH_TOKEN"] and time.time() < _token_cache["expires"]:
        return _token_cache["value"]
    data = urllib.parse.urlencode({
        "client_id": s["GMAIL_CLIENT_ID"], "client_secret": s["GMAIL_CLIENT_SECRET"],
        "refresh_token": s["GMAIL_REFRESH_TOKEN"], "grant_type": "refresh_token",
    }).encode()
    tokens = _request(TOKEN_URL, data)
    _token_cache.update(value=tokens["access_token"], key=s["GMAIL_REFRESH_TOKEN"],
                        expires=time.time() + int(tokens.get("expires_in", 3600)) - 120)
    return tokens["access_token"]


def build_message(config, to_email, code, minutes):
    sender = settings(config)["GMAIL_SENDER"]
    msg = EmailMessage()
    msg["Subject"] = f"{code} is your Creator Intelligence sign-in code"
    msg["From"] = formataddr((config.get("MAIL_SENDER_NAME") or "Creator Intelligence", sender))
    msg["To"] = to_email
    msg.set_content(
        f"Your one-time sign-in code is {code}.\n\n"
        f"It expires in {minutes} minutes and can be used only once.\n"
        "If you did not request this code, you can ignore this email.")
    msg.add_alternative(f"""
    <div style="font-family:Arial,sans-serif;max-width:420px;margin:auto;padding:24px;border:1px solid #e5e7eb;border-radius:12px">
      <h2 style="margin:0 0 8px;color:#0b1430">Creator Intelligence</h2>
      <p style="color:#374151">Your one-time sign-in code is:</p>
      <p style="font-size:32px;letter-spacing:8px;font-weight:bold;color:#3b6cf6;margin:12px 0">{code}</p>
      <p style="color:#6b7280;font-size:13px">It expires in {minutes} minutes and can be used only once.
      If you did not request this code, you can ignore this email.</p>
    </div>""", subtype="html")
    return msg


def send_message(config, msg):
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    headers = {"Authorization": f"Bearer {access_token(config)}", "Content-Type": "application/json"}
    return _request(SEND_URL, json.dumps({"raw": raw}).encode(), headers)


def send_otp_email(config, to_email: str, code: str, minutes: int) -> bool:
    """Send the code. Returns True when emailed, False in local dev mode. Raises MailError on failure."""
    if not is_configured(config):
        missing = [k for k, v in settings(config).items() if not v]
        if os.getenv("RENDER"):
            raise MailError("Gmail settings missing on the server: " + ", ".join(missing))
        print(f"\n[DEV MODE] OTP for {to_email}: {code}  (valid {minutes} min)\n", flush=True)
        return False
    send_message(config, build_message(config, to_email, code, minutes))
    return True
