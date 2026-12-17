import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

POSITIVE = {"love", "great", "helpful", "thanks", "awesome", "best", "clear", "amazing"}
NEGATIVE = {"bad", "worst", "boring", "hate", "awful", "terrible"}


def fake_score(text):
    """Tiny stand-in for the real analyzers so tests run without TextBlob/VADER installed."""
    words = set(text.lower().replace("!", " ").split())
    score = 0.6 * len(words & POSITIVE) - 0.6 * len(words & NEGATIVE)
    return max(-1.0, min(1.0, score))


@pytest.fixture
def fake_analyzers(monkeypatch):
    from ci import sentiment
    monkeypatch.setattr(sentiment, "textblob_scores", lambda t: (fake_score(t), 0.5))
    monkeypatch.setattr(sentiment, "vader_compound", lambda t: fake_score(t) * 0.9 + (0.1 if "!" in t else 0.0))


@pytest.fixture
def app(tmp_path, fake_analyzers):
    from app import create_app
    application = create_app({"TESTING": True, "SECRET_KEY": "test", "GOOGLE_SHEET_ID": "",
                              "GMAIL_SENDER": "", "GMAIL_CLIENT_ID": "", "GMAIL_CLIENT_SECRET": "", "GMAIL_REFRESH_TOKEN": "", "YOUTUBE_API_KEY": "test-key", "OTP_RESEND_SECONDS": 0})
    from ci.storage import LocalStorage
    application.storage = LocalStorage(str(tmp_path / "db.json"))
    return application
