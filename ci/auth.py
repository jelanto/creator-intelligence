"""One-time-password sign-in. Only an HMAC-SHA256 hash of each code is stored."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from .mailer import send_otp_email


class AuthError(Exception):
    """Error with a message safe to show to the user."""


def now():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.isoformat(timespec="seconds")


def generate_otp() -> str:
    return f"{secrets.randbelow(10**6):06d}"


def hash_otp(secret_key: str, email: str, code: str) -> str:
    msg = f"{email.lower()}:{code}".encode()
    return hmac.new(secret_key.encode(), msg, hashlib.sha256).hexdigest()


def _latest(storage, email, purpose):
    rows = storage.find("OTP_LOG", email=email.lower(), purpose=purpose)
    return max(rows, key=lambda r: r["created_at"]) if rows else None


def issue_otp(storage, config, email: str, purpose: str) -> bool:
    """Create, store and email a new OTP. Returns True if an email was sent (False in local dev mode)."""
    email = email.lower()
    last = _latest(storage, email, purpose)
    if last and str(last.get("is_used")).lower() != "true":
        age = (now() - datetime.fromisoformat(last["created_at"])).total_seconds()
        if age < config["OTP_RESEND_SECONDS"]:
            raise AuthError(f"Please wait {int(config['OTP_RESEND_SECONDS'] - age)} seconds before requesting a new code.")
    code = generate_otp()
    created = now()
    storage.append("OTP_LOG", {
        "otp_id": secrets.token_hex(8), "email": email,
        "otp_hash": hash_otp(config["SECRET_KEY"], email, code), "purpose": purpose,
        "created_at": iso(created), "expires_at": iso(created + timedelta(minutes=config["OTP_TTL_MINUTES"])),
        "attempts": 0, "is_used": "false",
    })
    try:
        return send_otp_email(config, email, code, config["OTP_TTL_MINUTES"])
    except Exception as err:  # MailError carries a plain-English reason for the logs
        print(f"[MAIL ERROR] {err}", flush=True)
        raise AuthError("We could not send the code email right now. Please try again in a minute.")


def verify_otp(storage, config, email: str, purpose: str, code: str) -> None:
    """Raises AuthError unless the code matches the latest unused, unexpired OTP."""
    email = email.lower()
    code = (code or "").strip()
    rec = _latest(storage, email, purpose)
    if not rec or str(rec.get("is_used")).lower() == "true":
        raise AuthError("No active code found. Please request a new one.")
    if now() > datetime.fromisoformat(rec["expires_at"]):
        raise AuthError("This code has expired. Please request a new one.")
    attempts = int(rec.get("attempts") or 0) + 1
    if attempts > config["OTP_MAX_ATTEMPTS"]:
        storage.update("OTP_LOG", "otp_id", rec["otp_id"], {"is_used": "true"})
        raise AuthError("Too many wrong attempts. Please request a new code.")
    if not hmac.compare_digest(rec["otp_hash"], hash_otp(config["SECRET_KEY"], email, code)):
        storage.update("OTP_LOG", "otp_id", rec["otp_id"], {"attempts": attempts})
        raise AuthError("That code is not correct. Please check and try again.")
    storage.update("OTP_LOG", "otp_id", rec["otp_id"], {"is_used": "true", "attempts": attempts})
