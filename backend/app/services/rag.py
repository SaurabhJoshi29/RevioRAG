"""Generate grounded answers and summaries using the local Ollama model."""

import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


class LocalModelError(Exception):
    """Raised when the local Ollama model cannot answer the request."""


def _call_ollama(messages: list[dict], response_format: str | None = None) -> str:
    model_name = os.getenv("OLLAMA_MODEL", "qwen3:1.7b")
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    request_body: dict = {
        "model": model_name,
        "messages": messages,
        "stream": False,
        "think": False,
        "options": {"temperature": 0.2},
    }
    if response_format:
        request_body["format"] = response_format

    request = Request(
        f"{base_url}/api/chat",
        data=json.dumps(request_body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=180) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise LocalModelError(
            "Couldn't reach Ollama. Make sure Ollama is running and the configured model is installed."
        ) from exc

    content = result.get("message", {}).get("content", "").strip()
    if not content:
        raise LocalModelError("Ollama returned an empty answer. Please try again.")
    return content


def answer_from_chunks(question: str, chunks: list[dict]) -> str:
    context = "\n\n".join(
        f"[{index}] {chunk['text']}"
        for index, chunk in enumerate(chunks, start=1)
    )
    user_prompt = (
        "Answer the question using only the transcript excerpts below. "
        "If they do not contain enough information, say so clearly. "
        "Cite supporting excerpts with their bracketed numbers, such as [1]. "
        "Do not invent facts or timestamps.\n\n"
        f"TRANSCRIPT EXCERPTS:\n{context}\n\nQUESTION:\n{question}"
    )
    return _call_ollama(
        [
            {
                "role": "system",
                "content": "You answer questions about videos accurately and concisely.",
            },
            {"role": "user", "content": user_prompt},
        ]
    )


def summarize_video(chunks: list[dict]) -> dict:
    """Create a concise summary and timestamp-linked topics from indexed chunks."""
    context = "\n\n".join(
        f"[{index}] ({chunk['start_seconds']:.1f}-{chunk['end_seconds']:.1f} seconds) {chunk['text']}"
        for index, chunk in enumerate(chunks, start=1)
    )
    prompt = (
        "Summarize the video transcript excerpts below. Return JSON with exactly "
        "these keys: summary (a concise paragraph) and topics (an array of 3 to 6 "
        "objects, each with title, description, and source_number). Use only the "
        "provided transcript. Every source_number must be an excerpt number shown "
        "below and should point to the best starting point for that topic. Do not "
        "invent facts or timestamps.\n\n"
        f"TRANSCRIPT EXCERPTS:\n{context}"
    )
    content = _call_ollama(
        [
            {
                "role": "system",
                "content": "You summarize video transcripts accurately and return only the requested data.",
            },
            {"role": "user", "content": prompt},
        ],
        response_format="json",
    )

    try:
        result = json.loads(content)
        if not isinstance(result.get("summary"), str) or not isinstance(result.get("topics"), list):
            raise ValueError("Missing summary or topics.")
    except (json.JSONDecodeError, ValueError, AttributeError) as exc:
        raise LocalModelError("The local model returned an invalid summary. Please try again.") from exc

    topics = []
    for topic in result["topics"][:6]:
        if not isinstance(topic, dict):
            continue
        try:
            source_number = int(topic.get("source_number", 0))
        except (TypeError, ValueError):
            continue
        if not 1 <= source_number <= len(chunks):
            continue
        source_chunk = chunks[source_number - 1]
        topics.append(
            {
                "title": str(topic.get("title", "Topic")),
                "description": str(topic.get("description", "")),
                "start_seconds": source_chunk["start_seconds"],
            }
        )

    return {"summary": result["summary"], "topics": topics}
