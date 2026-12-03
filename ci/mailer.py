"""Sends OTP emails through Gmail SMTP. If no mail account is configured (local development),
the code is printed in the terminal instead."""
import smtplib
from email.message import EmailMessage
from email.utils import formataddr


def send_otp_email(config, to_email: str, code: str, minutes: int) -> bool:
    user, password = config.get("MAIL_USER"), config.get("MAIL_APP_PASSWORD")
    if not user or not password:
        print(f"\n[DEV MODE] OTP for {to_email}: {code}  (valid {minutes} min)\n", flush=True)
        return False

    msg = EmailMessage()
    msg["Subject"] = f"{code} is your Creator Intelligence sign-in code"
    msg["From"] = formataddr((config.get("MAIL_SENDER_NAME", "Creator Intelligence"), user))
    msg["To"] = to_email
    msg.set_content(
        f"Your one-time sign-in code is {code}.\n\n"
        f"It expires in {minutes} minutes and can be used only once.\n"
        "If you did not request this code, you can ignore this email."
    )
    msg.add_alternative(f"""
    <div style="font-family:Arial,sans-serif;max-width:420px;margin:auto;padding:24px;border:1px solid #e5e7eb;border-radius:12px">
      <h2 style="margin:0 0 8px;color:#0b1430">Creator Intelligence</h2>
      <p style="color:#374151">Your one-time sign-in code is:</p>
      <p style="font-size:32px;letter-spacing:8px;font-weight:bold;color:#3b6cf6;margin:12px 0">{code}</p>
      <p style="color:#6b7280;font-size:13px">It expires in {minutes} minutes and can be used only once.
      If you did not request this code, you can ignore this email.</p>
    </div>""", subtype="html")

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20) as s:
        s.login(user, password)
        s.send_message(msg)
    return True
