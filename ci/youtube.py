"""YouTube Data API v3: video ID extraction, video details and comment collection."""
import re

ID_RE = re.compile(r"(?:v=|/youtu\.be/|youtu\.be/|/embed/|/shorts/|/live/|/v/)([A-Za-z0-9_-]{11})")
BARE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


class YouTubeError(Exception):
    """An error with a message that is safe to show to the user."""


def extract_video_id(url: str):
    """Return the 11-character video ID from any common YouTube link, or None."""
    if not url:
        return None
    url = url.strip()
    if BARE_ID_RE.match(url):
        return url
    m = ID_RE.search(url)
    return m.group(1) if m else None


def get_client(api_key: str):
    if not api_key:
        raise YouTubeError("The YouTube API key is not configured. Add YOUTUBE_API_KEY to your .env file.")
    from googleapiclient.discovery import build  # imported lazily
    return build("youtube", "v3", developerKey=api_key, cache_discovery=False)


def _reason(err) -> str:
    """Read the error reason from a googleapiclient HttpError."""
    try:
        import json
        data = json.loads(err.content.decode("utf-8"))
        return data["error"]["errors"][0].get("reason", "")
    except Exception:  # noqa: BLE001
        return ""


def _friendly(err) -> YouTubeError:
    reason = _reason(err)
    messages = {
        "commentsDisabled": "Comments are turned off for this video, so it cannot be analysed.",
        "quotaExceeded": "The daily YouTube API quota has been used up. Please try again tomorrow.",
        "videoNotFound": "This video could not be found. It may be private or deleted.",
        "forbidden": "Access to this video's comments is not allowed.",
        "keyInvalid": "The YouTube API key is invalid. Check YOUTUBE_API_KEY.",
    }
    return YouTubeError(messages.get(reason, "YouTube returned an error. Please check the link and try again."))


def fetch_video(client, video_id: str) -> dict:
    """Title, channel, publish date, thumbnail and statistics for one video."""
    try:
        resp = client.videos().list(part="snippet,statistics", id=video_id).execute()
    except Exception as err:  # googleapiclient.errors.HttpError
        raise _friendly(err) from err
    items = resp.get("items", [])
    if not items:
        raise YouTubeError("This video could not be found. It may be private or deleted.")
    item = items[0]
    sn, st = item["snippet"], item.get("statistics", {})
    thumbs = sn.get("thumbnails", {})
    thumb = (thumbs.get("high") or thumbs.get("medium") or thumbs.get("default") or {}).get("url", "")
    return {
        "video_id": video_id,
        "title": sn.get("title", ""),
        "channel": sn.get("channelTitle", ""),
        "published": sn.get("publishedAt", "")[:10],
        "thumbnail": thumb,
        "views": int(st.get("viewCount", 0)),
        "likes": int(st["likeCount"]) if "likeCount" in st else None,   # None when likes are hidden
        "comments": int(st.get("commentCount", 0)),
    }


def fetch_comments(client, video_id: str, limit: int = 1000) -> list:
    """Top-level public comments, 100 per request, up to `limit`."""
    comments, token = [], None
    while len(comments) < limit:
        try:
            resp = client.commentThreads().list(
                part="snippet", videoId=video_id, maxResults=100,
                pageToken=token, textFormat="plainText", order="relevance",
            ).execute()
        except Exception as err:
            raise _friendly(err) from err
        for item in resp.get("items", []):
            comments.append(item["snippet"]["topLevelComment"]["snippet"].get("textDisplay", ""))
        token = resp.get("nextPageToken")
        if not token:
            break
    return comments[:limit]
