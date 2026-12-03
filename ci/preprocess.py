"""Comment cleaning. Capital letters, punctuation and emojis are kept on purpose,
because VADER uses them to judge how strong a sentiment is."""
import html
import re

URL_RE = re.compile(r"https?://\S+|www\.\S+")
TIME_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
SPACE_RE = re.compile(r"\s+")


def clean(text: str) -> str:
    text = html.unescape(text or "")
    text = URL_RE.sub(" ", text)
    text = TIME_RE.sub(" ", text)
    return SPACE_RE.sub(" ", text).strip()


def preprocess(comments: list) -> list:
    """Clean every comment, then drop empty ones and exact duplicates (order kept)."""
    cleaned = (clean(c) for c in comments)
    return list(dict.fromkeys(c for c in cleaned if c))
