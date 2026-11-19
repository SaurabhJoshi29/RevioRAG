"""Fetch timestamped captions from a YouTube video."""

from youtube_transcript_api import YouTubeTranscriptApi


class TranscriptFetchError(Exception):
    """Raised when the video's captions cannot be fetched."""


def fetch_transcript(video_id: str) -> dict:
    """Return transcript snippets and language metadata for a video ID."""
    try:
        transcript = YouTubeTranscriptApi().fetch(video_id, languages=["en", "hi"])
    except Exception as exc:
        raise TranscriptFetchError(
            "Couldn't retrieve captions. This video may not have accessible English or Hindi captions."
        ) from exc

    return {
        "video_id": video_id,
        "language": transcript.language,
        "language_code": transcript.language_code,
        "is_generated": transcript.is_generated,
        "snippets": [
            {
                "text": snippet.text,
                "start": snippet.start,
                "duration": snippet.duration,
            }
            for snippet in transcript
        ],
    }
