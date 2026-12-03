"""Application settings, read from environment variables (or a local .env file)."""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Flask
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"

    # YouTube Data API v3
    YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")
    MAX_COMMENTS = int(os.getenv("MAX_COMMENTS", "1000"))

    # Gmail SMTP (use a Google "App password", not your normal password)
    MAIL_USER = os.getenv("MAIL_USER", "")
    MAIL_APP_PASSWORD = os.getenv("MAIL_APP_PASSWORD", "")
    MAIL_SENDER_NAME = os.getenv("MAIL_SENDER_NAME", "Creator Intelligence")
    GMAIL_CLIENT_ID = os.getenv("GMAIL_CLIENT_ID", "")          # Gmail API (HTTPS) - works on Render
    GMAIL_CLIENT_SECRET = os.getenv("GMAIL_CLIENT_SECRET", "")
    GMAIL_REFRESH_TOKEN = os.getenv("GMAIL_REFRESH_TOKEN", "")
    BREVO_API_KEY = os.getenv("BREVO_API_KEY", "")          # needed on Render free plan (SMTP blocked)
    MAIL_SENDER_EMAIL = os.getenv("MAIL_SENDER_EMAIL", "")  # sender verified in Brevo

    # OTP settings
    OTP_TTL_MINUTES = int(os.getenv("OTP_TTL_MINUTES", "5"))
    OTP_RESEND_SECONDS = int(os.getenv("OTP_RESEND_SECONDS", "60"))
    OTP_MAX_ATTEMPTS = int(os.getenv("OTP_MAX_ATTEMPTS", "5"))

    # Google Sheets storage. If GOOGLE_SHEET_ID is empty, a local JSON store is used instead.
    GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "")
    # Either a path to the service-account JSON file, or the JSON text itself (handy on Render).
    GOOGLE_CREDENTIALS = os.getenv("GOOGLE_CREDENTIALS", "credentials.json")

    # Sentiment thresholds (VADER authors' recommended cut-offs)
    POS_THRESHOLD = 0.05
    NEG_THRESHOLD = -0.05
