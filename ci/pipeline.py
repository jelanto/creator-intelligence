"""The full analysis: link -> YouTube data -> cleaning -> sentiment -> summary."""
import json
import secrets
from datetime import datetime, timezone

from . import youtube
from .metrics import summarize
from .preprocess import preprocess
from .sentiment import score_comments

MIN_COMMENTS = 5


class AnalysisError(Exception):
    """Error with a message safe to show to the user."""


def run_analysis(config, url: str, email: str) -> dict:
    video_id = youtube.extract_video_id(url)
    if not video_id:
        raise AnalysisError("That doesn't look like a YouTube video link. Please paste the full link.")
    try:
        client = youtube.get_client(config["YOUTUBE_API_KEY"])
        video = youtube.fetch_video(client, video_id)
        raw = youtube.fetch_comments(client, video_id, config["MAX_COMMENTS"])
    except youtube.YouTubeError as err:
        raise AnalysisError(str(err)) from err

    comments = preprocess(raw)
    if len(comments) < MIN_COMMENTS:
        raise AnalysisError(f"This video has only {len(comments)} usable comments; at least {MIN_COMMENTS} are needed.")

    df = score_comments(comments, config["POS_THRESHOLD"], config["NEG_THRESHOLD"])
    s = summarize(df, video)

    record = {
        "analysis_id": secrets.token_hex(6),
        "email": email.lower(),
        **{k: video[k] for k in ("video_id", "published", "thumbnail", "views", "comments")},
        "video_title": video["title"], "channel": video["channel"],
        "likes": "" if video["likes"] is None else video["likes"],
        **{k: ("" if v is None else v) for k, v in s.items() if k != "top_words"},
        "top_words": json.dumps(s["top_words"]),
        "analysed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    return record
