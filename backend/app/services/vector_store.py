"""Create local embeddings and store timestamped chunks in ChromaDB."""

import os
from functools import lru_cache
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    model_name = os.getenv(
        "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
    )
    return SentenceTransformer(model_name)


def store_transcript_chunks(video_id: str, chunks: list[dict]) -> int:
    """Embed chunks locally and persist them with video/timestamp metadata."""
    if not chunks:
        return 0

    configured_path = Path(os.getenv("CHROMA_PATH", "./db/chroma"))
    database_path = (
        configured_path
        if configured_path.is_absolute()
        else PROJECT_ROOT / configured_path
    )
    database_path.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(path=str(database_path))
    collection = client.get_or_create_collection(
        name="video_transcripts",
        metadata={"hnsw:space": "cosine"},
    )

    # Re-indexing a video replaces its previous chunks instead of duplicating them.
    collection.delete(where={"video_id": video_id})

    documents = [chunk["text"] for chunk in chunks]
    embeddings = get_embedding_model().encode_document(
        documents,
        show_progress_bar=False,
    )
    collection.add(
        ids=[f"{video_id}-{index:05d}" for index in range(len(chunks))],
        documents=documents,
        embeddings=embeddings.tolist(),
        metadatas=[
            {
                "video_id": video_id,
                "chunk_index": index,
                "start_seconds": chunk["start_seconds"],
                "end_seconds": chunk["end_seconds"],
            }
            for index, chunk in enumerate(chunks)
        ],
    )
    return len(chunks)


def search_transcript_chunks(video_id: str, question: str, top_k: int = 4) -> list[dict]:
    """Find the closest caption chunks, restricted to one indexed video."""
    configured_path = Path(os.getenv("CHROMA_PATH", "./db/chroma"))
    database_path = (
        configured_path
        if configured_path.is_absolute()
        else PROJECT_ROOT / configured_path
    )
    client = chromadb.PersistentClient(path=str(database_path))
    collection = client.get_or_create_collection(
        name="video_transcripts",
        metadata={"hnsw:space": "cosine"},
    )

    matching_chunks = collection.get(
        where={"video_id": video_id},
        limit=top_k,
        include=["metadatas"],
    )
    video_chunk_count = len(matching_chunks["ids"])
    if video_chunk_count == 0:
        return []

    query_embedding = get_embedding_model().encode_query(question)
    result = collection.query(
        query_embeddings=[query_embedding.tolist()],
        n_results=min(top_k, video_chunk_count),
        where={"video_id": video_id},
        include=["documents", "metadatas", "distances"],
    )

    documents = result["documents"][0]
    metadatas = result["metadatas"][0]
    return [
        {
            "text": document,
            "start_seconds": metadata["start_seconds"],
            "end_seconds": metadata["end_seconds"],
            "distance": result["distances"][0][index],
        }
        for index, (document, metadata) in enumerate(zip(documents, metadatas))
    ]


def get_transcript_chunks(video_id: str) -> list[dict]:
    """Return all indexed chunks for one video in their original order."""
    configured_path = Path(os.getenv("CHROMA_PATH", "./db/chroma"))
    database_path = (
        configured_path
        if configured_path.is_absolute()
        else PROJECT_ROOT / configured_path
    )
    client = chromadb.PersistentClient(path=str(database_path))
    collection = client.get_or_create_collection(
        name="video_transcripts",
        metadata={"hnsw:space": "cosine"},
    )
    result = collection.get(
        where={"video_id": video_id},
        include=["documents", "metadatas"],
    )
    chunks = [
        {
            "text": document,
            "chunk_index": metadata["chunk_index"],
            "start_seconds": metadata["start_seconds"],
            "end_seconds": metadata["end_seconds"],
        }
        for document, metadata in zip(result["documents"], result["metadatas"])
    ]
    return sorted(chunks, key=lambda chunk: chunk["chunk_index"])
