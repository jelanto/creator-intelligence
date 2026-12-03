import pandas as pd
import pytest

from ci.metrics import cohen_kappa, kappa_strength, summarize, top_words
from ci.preprocess import clean, preprocess
from ci.sentiment import label, score_comments
from ci.youtube import extract_video_id


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ?si=abc",
    "https://www.youtube.com/embed/dQw4w9WgXcQ",
    "https://www.youtube.com/shorts/dQw4w9WgXcQ",
    "https://m.youtube.com/watch?feature=share&v=dQw4w9WgXcQ&t=10",
    "dQw4w9WgXcQ",
])
def test_extract_video_id(url):
    assert extract_video_id(url) == "dQw4w9WgXcQ"


@pytest.mark.parametrize("url", ["", "hello", "https://example.com/watch?v=short"])
def test_extract_video_id_invalid(url):
    assert extract_video_id(url) is None


def test_clean_keeps_emphasis():
    assert clean("Nice!! https://x.co/abc 2:15 &amp; GREAT 😀") == "Nice!! & GREAT 😀"


def test_preprocess_drops_empty_and_duplicates():
    assert preprocess(["hi", "  ", "hi", "https://only.link", "bye"]) == ["hi", "bye"]


@pytest.mark.parametrize("score,expected", [(0.05, "positive"), (0.049, "neutral"), (-0.05, "negative"), (0, "neutral")])
def test_label_thresholds(score, expected):
    assert label(score) == expected


def test_cohen_kappa_matches_hand_calculation():
    a = ["positive"] * 5 + ["negative"] * 5
    b = ["positive"] * 4 + ["negative"] * 6
    po, k = cohen_kappa(a, b)
    assert po == pytest.approx(0.9)
    assert k == pytest.approx(0.8)          # pe = 0.5*0.4 + 0.5*0.6 = 0.5 -> (0.9-0.5)/0.5
    assert kappa_strength(k) == "Substantial"


def test_kappa_perfect_and_empty():
    assert cohen_kappa(["a", "a"], ["a", "a"]) == (1.0, 1.0)
    assert cohen_kappa([], []) == (0.0, 0.0)


def test_top_words_filters_stopwords_and_blocked():
    words = dict(top_words(["This is a great great video, damn great", "great tutorial"]))
    assert words["great"] == 4 and "this" not in words and "damn" not in words


def test_summarize_ratios_and_hidden_likes(fake_analyzers):
    df = score_comments(["love it", "worst ever", "ok", "great and helpful"])
    s = summarize(df, {"views": 1000, "likes": 50, "comments": 10})
    assert s["n"] == 4 and s["lvr"] == 5.0 and s["cvr"] == 1.0
    assert s["pos_pct"] + s["neu_pct"] + s["neg_pct"] == pytest.approx(100)
    hidden = summarize(df, {"views": 1000, "likes": None, "comments": 10})
    assert hidden["lvr"] is None
    zero = summarize(df, {"views": 0, "likes": 0, "comments": 0})
    assert zero["lvr"] is None and zero["cvr"] is None
