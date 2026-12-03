"""Sends OTP emails. Render's free plan blocks outbound SMTP ports 25/465/587, so on Render
use one of the HTTPS (port 443) options:
- Gmail API, when GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET and GMAIL_REFRESH_TOKEN are set
  (run get_gmail_token.py once on your laptop to get the refresh token).
- Brevo HTTP API, when BREVO_API_KEY is set.
- Gmail SMTP (port 465) when MAIL_USER and MAIL_APP_PASSWORD are set (works locally).
If neither is configured (local development), the code is printed in the terminal instead."""
import base64
import json
import smtplib
import urllib.parse
import urllib.request
from email.message import EmailMessage
from email.utils import formataddr


def _text(code, minutes):
    return (f"Your one-time sign-in code is {code}.\n\n"
            f"It expires in {minutes} minutes and can be used only once.\n"
            "If you did not request this code, you can ignore this email.")


def _html(code, minutes):
    return f"""
    <div style="font-family:Arial,sans-serif;max-width:420px;margin:auto;padding:24px;border:1px solid #e5e7eb;border-radius:12px">
      <h2 style="margin:0 0 8px;color:#0b1430">Creator Intelligence</h2>
      <p style="color:#374151">Your one-time sign-in code is:</p>
      <p style="font-size:32px;letter-spacing:8px;font-weight:bold;color:#3b6cf6;margin:12px 0">{code}</p>
      <p style="color:#6b7280;font-size:13px">It expires in {minutes} minutes and can be used only once.
      If you did not request this code, you can ignore this email.</p>
    </div>"""


def _send_brevo(config, to_email, code, minutes):
    sender = config.get("MAIL_SENDER_EMAIL") or config.get("MAIL_USER")
    body = {
        "sender": {"name": config.get("MAIL_SENDER_NAME", "Creator Intelligence"), "email": sender},
        "to": [{"email": to_email}],
        "subject": f"{code} is your Creator Intelligence sign-in code",
        "textContent": _text(code, minutes),
        "htmlContent": _html(code, minutes),
    }
    req = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email", data=json.dumps(body).encode(), method="POST",
        headers={"api-key": config["BREVO_API_KEY"], "Content-Type": "application/json", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return 200 <= r.status < 300


def _build_message(config, sender, to_email, code, minutes):
    msg = EmailMessage()
    msg["Subject"] = f"{code} is your Creator Intelligence sign-in code"
    msg["From"] = formataddr((config.get("MAIL_SENDER_NAME", "Creator Intelligence"), sender))
    msg["To"] = to_email
    msg.set_content(_text(code, minutes))
    msg.add_alternative(_html(code, minutes), subtype="html")
    return msg


def _gmail_access_token(config):
    data = urllib.parse.urlencode({
        "client_id": config["GMAIL_CLIENT_ID"], "client_secret": config["GMAIL_CLIENT_SECRET"],
        "refresh_token": config["GMAIL_REFRESH_TOKEN"], "grant_type": "refresh_token",
    }).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", data=data, timeout=20) as r:
        return json.loads(r.read())["access_token"]


def _send_gmail_api(config, to_email, code, minutes):
    sender = config.get("MAIL_USER") or config.get("MAIL_SENDER_EMAIL")
    raw = base64.urlsafe_b64encode(_build_message(config, sender, to_email, code, minutes).as_bytes()).decode()
    req = urllib.request.Request(
        "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
        data=json.dumps({"raw": raw}).encode(), method="POST",
        headers={"Authorization": f"Bearer {_gmail_access_token(config)}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return 200 <= r.status < 300


def send_otp_email(config, to_email: str, code: str, minutes: int) -> bool:
    if config.get("GMAIL_REFRESH_TOKEN") and config.get("GMAIL_CLIENT_ID"):
        return _send_gmail_api(config, to_email, code, minutes)
    if config.get("BREVO_API_KEY"):
        return _send_brevo(config, to_email, code, minutes)
    user, password = config.get("MAIL_USER"), config.get("MAIL_APP_PASSWORD")
    if not user or not password:
        print(f"\n[DEV MODE] OTP for {to_email}: {code}  (valid {minutes} min)\n", flush=True)
        return False

    msg = _build_message(config, user, to_email, code, minutes)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as s:
        s.login(user, password)
        s.send_message(msg)
    return True
