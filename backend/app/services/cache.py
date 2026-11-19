"""Small JSON cache for fetched transcripts and generated summaries."""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CACHE_DIR = PROJECT_ROOT / "db" / "cache"


def load_video_cache(video_id: str) -> dict:
    cache_path = CACHE_DIR / f"{video_id}.json"
    try:
        return json.loads(cache_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def update_video_cache(video_id: str, updates: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE_DIR / f"{video_id}.json"
    current = load_video_cache(video_id)
    current.update(updates)

    temporary_path = cache_path.with_suffix(".json.tmp")
    temporary_path.write_text(
        json.dumps(current, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_path.replace(cache_path)
