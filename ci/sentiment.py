"""Comment-level sentiment scoring with TextBlob and VADER."""
from functools import lru_cache

import pandas as pd

POS, NEU, NEG = "positive", "neutral", "negative"
CLASSES = (POS, NEU, NEG)


def label(score: float, pos: float = 0.05, neg: float = -0.05) -> str:
    if score >= pos:
        return POS
    if score <= neg:
        return NEG
    return NEU


@lru_cache(maxsize=1)
def _vader():
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    return SentimentIntensityAnalyzer()


def textblob_scores(text: str):
    """(polarity, subjectivity) from TextBlob."""
    from textblob import TextBlob
    s = TextBlob(text).sentiment
    return float(s.polarity), float(s.subjectivity)


def vader_compound(text: str) -> float:
    return float(_vader().polarity_scores(text)["compound"])


def score_comments(comments: list, pos: float = 0.05, neg: float = -0.05) -> pd.DataFrame:
    """One row per comment with both analyzers' scores, labels and the hybrid score."""
    rows = []
    for text in comments:
        polarity, subjectivity = textblob_scores(text)
        compound = vader_compound(text)
        rows.append({
            "text": text,
            "polarity": polarity,
            "subjectivity": subjectivity,
            "compound": compound,
            "hybrid": 0.5 * polarity + 0.5 * compound,
            "tb_label": label(polarity, pos, neg),
            "vader_label": label(compound, pos, neg),
        })
    return pd.DataFrame(rows, columns=["text", "polarity", "subjectivity", "compound",
                                       "hybrid", "tb_label", "vader_label"])
