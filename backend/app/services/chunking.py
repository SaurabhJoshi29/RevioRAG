"""Group caption snippets into timestamped chunks for semantic search."""

from collections.abc import Sequence


def chunk_snippets(snippets: Sequence[dict], max_words: int = 120) -> list[dict]:
    """Group nearby captions while preserving each chunk's video time range."""
    chunks: list[dict] = []
    current_text: list[str] = []
    current_start: float | None = None
    current_end = 0.0
    current_word_count = 0

    def save_chunk() -> None:
        if not current_text or current_start is None:
            return
        chunks.append(
            {
                "text": " ".join(current_text).strip(),
                "start_seconds": current_start,
                "end_seconds": current_end,
            }
        )

    for snippet in snippets:
        text = snippet["text"].strip()
        if not text:
            continue

        word_count = len(text.split())
        if current_text and current_word_count + word_count > max_words:
            save_chunk()
            current_text = []
            current_start = None
            current_word_count = 0

        start = float(snippet["start"])
        end = start + float(snippet["duration"])
        if current_start is None:
            current_start = start
        current_text.append(text)
        current_word_count += word_count
        current_end = end

    save_chunk()
    return chunks
