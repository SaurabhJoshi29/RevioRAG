from pathlib import Path
import re
import logging
from urllib.parse import parse_qs, urlparse

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.staticfiles import StaticFiles

from app.services.youtube import TranscriptFetchError, fetch_transcript
from app.services.chunking import chunk_snippets
from app.services.vector_store import (
    get_transcript_chunks,
    search_transcript_chunks,
    store_transcript_chunks,
)
from app.services.rag import LocalModelError, answer_from_chunks, summarize_video
from app.services.cache import load_video_cache, update_video_cache

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend" / "static"

app = FastAPI(title="RevioRAG", version="0.1.0")
logger = logging.getLogger(__name__)

YOUTUBE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{11}$")
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}


class VideoRequest(BaseModel):
    video_url: str


class QuestionRequest(BaseModel):
    question: str


def extract_youtube_video_id(video_url: str) -> str:
    parsed = urlparse(video_url.strip())
    host = (parsed.hostname or "").lower()

    if host == "youtu.be":
        candidate = parsed.path.strip("/").split("/")[0]
    elif host in YOUTUBE_HOSTS:
        path_parts = [part for part in parsed.path.split("/") if part]
        if parsed.path == "/watch":
            candidate = parse_qs(parsed.query).get("v", [""])[0]
        elif len(path_parts) >= 2 and path_parts[0] in {"shorts", "embed", "live"}:
            candidate = path_parts[1]
        else:
            candidate = ""
    else:
        candidate = ""

    if not YOUTUBE_ID_PATTERN.fullmatch(candidate):
        raise HTTPException(
            status_code=422,
            detail="Enter a valid YouTube video URL (watch, youtu.be, shorts, embed, or live).",
        )

    return candidate


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "app": "RevioRAG"}


@app.post("/api/videos")
def validate_video(request: VideoRequest) -> dict[str, str]:
    video_id = extract_youtube_video_id(request.video_url)
    return {"status": "url_validated", "video_id": video_id}


@app.post("/api/videos/{video_id}/transcript")
def get_video_transcript(video_id: str) -> dict:
    if not YOUTUBE_ID_PATTERN.fullmatch(video_id):
        raise HTTPException(status_code=422, detail="Invalid YouTube video ID.")

    cached_video = load_video_cache(video_id)
    cached_transcript = cached_video.get("transcript")
    existing_chunks = get_transcript_chunks(video_id)
    if existing_chunks:
        if cached_transcript:
            return {
                **cached_transcript,
                "snippet_count": len(cached_transcript["snippets"]),
                "chunks_stored": len(existing_chunks),
                "cached": True,
                "caption_count_known": True,
            }
        # Older indexes predate the JSON cache. Reuse their chunks instead of
        # re-fetching captions and recomputing embeddings.
        return {
            "video_id": video_id,
            "language": "saved transcript",
            "language_code": "",
            "is_generated": False,
            "snippets": [
                {
                    "text": chunk["text"],
                    "start": chunk["start_seconds"],
                    "duration": max(0.0, chunk["end_seconds"] - chunk["start_seconds"]),
                }
                for chunk in existing_chunks
            ],
            "snippet_count": 0,
            "chunks_stored": len(existing_chunks),
            "cached": True,
            "caption_count_known": False,
        }

    try:
        transcript = fetch_transcript(video_id)
    except TranscriptFetchError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    chunks = chunk_snippets(transcript["snippets"])
    try:
        stored_count = store_transcript_chunks(video_id, chunks)
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Captions were fetched, but local embedding/storage failed. Check that chromadb and sentence-transformers are installed.",
        ) from exc

    transcript["snippet_count"] = len(transcript["snippets"])
    transcript["chunks_stored"] = stored_count
    transcript["cached"] = False
    transcript["caption_count_known"] = True
    update_video_cache(
        video_id,
        {
            "transcript": {
                key: transcript[key]
                for key in ("video_id", "language", "language_code", "is_generated", "snippets")
            }
        },
    )
    return transcript


@app.post("/api/videos/{video_id}/ask")
def ask_about_video(video_id: str, request: QuestionRequest) -> dict:
    if not YOUTUBE_ID_PATTERN.fullmatch(video_id):
        raise HTTPException(status_code=422, detail="Invalid YouTube video ID.")

    question = request.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Enter a question about the video.")

    try:
        chunks = search_transcript_chunks(video_id, question)
    except Exception as exc:
        logger.exception("Transcript search failed for video %s", video_id)
        raise HTTPException(
            status_code=500,
            detail="Transcript search failed. Check the server terminal for details.",
        ) from exc

    if not chunks:
        raise HTTPException(
            status_code=404,
            detail="No indexed transcript chunks were found for this video.",
        )

    try:
        answer = answer_from_chunks(question, chunks)
    except LocalModelError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    sources = [
        {
            "start_seconds": chunk["start_seconds"],
            "end_seconds": chunk["end_seconds"],
            "text": chunk["text"],
        }
        for chunk in chunks
    ]
    return {"video_id": video_id, "answer": answer, "sources": sources}


@app.post("/api/videos/{video_id}/summary")
def summarize_indexed_video(video_id: str) -> dict:
    if not YOUTUBE_ID_PATTERN.fullmatch(video_id):
        raise HTTPException(status_code=422, detail="Invalid YouTube video ID.")

    cached_summary = load_video_cache(video_id).get("summary")
    if cached_summary:
        return {"video_id": video_id, **cached_summary, "cached": True}

    chunks = get_transcript_chunks(video_id)
    if not chunks:
        raise HTTPException(
            status_code=404,
            detail="This video is not indexed yet. Submit its URL with Index video first.",
        )

    try:
        summary = summarize_video(chunks)
    except LocalModelError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    update_video_cache(video_id, {"summary": summary})
    return {"video_id": video_id, **summary, "cached": False}


app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
