"""YouTube transcript fetcher. Needs: pip install youtube-transcript-api"""


def get_transcript(url_or_id: str) -> tuple:
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError:
        raise RuntimeError("Install: pip install youtube-transcript-api")

    vid = _extract_video_id(url_or_id)
    if not vid:
        raise ValueError("Could not extract video ID.")

    try:
        api = YouTubeTranscriptApi()
        fetched = api.fetch(vid)
        text = " ".join(seg.text for seg in fetched)
        return text, vid
    except Exception as e:
        raise RuntimeError(f"Transcript failed: {e}")


def _extract_video_id(s: str) -> str:
    s = s.strip()
    # Strip timestamp / start param from youtu.be URLs
    s = s.split("?t=")[0].split("&t=")[0].split("?si=")[0]
    if len(s) == 11 and "/" not in s and "." not in s:
        return s
    for pattern in ("youtu.be/", "v=", "/embed/", "/shorts/"):
        if pattern in s:
            after = s.split(pattern)[1]
            # Strip any trailing timestamp params
            after = after.split("?t=")[0].split("&t=")[0]
            after = after.split("?si=")[0]
            return after.split("?")[0].split("&")[0]
    return ""
