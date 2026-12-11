"""Retrieval for the Knowledge agent: find the official SJSU passages closest to a question.

`retrieve(query, category)` embeds the question with the same model the index was built
with (Chroma's default ONNX all-MiniLM-L6-v2, 384 dimensions, no key, no PyTorch) and
returns the top passages with a score of 1 - cosine distance, best first. A category
narrows the search to that area plus GENERAL pages; if that finds nothing, it searches
everything. Knowledge compares the top score with RETRIEVAL_MIN_SCORE to decide whether
any SJSU source supports an answer.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

IN_SCOPE_CATEGORIES = ("LOGIN_MFA", "WIFI_VPN", "CANVAS_SOFTWARE")
GENERAL = "GENERAL"


@dataclass(frozen=True)
class Passage:
    text: str
    title: str
    url: str
    category: str
    chunk_id: str
    score: float


def score_from_distance(distance: float) -> float:
    """Cosine similarity from Chroma's cosine distance (1 = same direction)."""
    return 1.0 - float(distance)


def category_where(category: str | None) -> dict | None:
    """Chroma metadata filter for one in-scope category plus GENERAL; None means no filter."""
    if category in IN_SCOPE_CATEGORIES:
        return {"category": {"$in": [category, GENERAL]}}
    return None


# --- Chroma plumbing (shared with ingest) ---------------------------------------------


def open_client(path: Path):
    import chromadb

    # Telemetry off: nothing about this app's use leaves the machine.
    return chromadb.PersistentClient(
        path=str(path), settings=chromadb.Settings(anonymized_telemetry=False)
    )


def embedding_function():
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

    return DefaultEmbeddingFunction()


def create_collection(client, name: str):
    """A fresh, empty collection using cosine distance (any old one is deleted first)."""
    if name in {c.name for c in client.list_collections()}:
        client.delete_collection(name)
    return client.create_collection(
        name=name,
        embedding_function=embedding_function(),
        configuration={"hnsw": {"space": "cosine"}},
    )


@lru_cache(maxsize=1)
def default_collection():
    """The app's collection, opened once per process."""
    from techassist.config import load_settings

    settings = load_settings()
    client = open_client(settings.chroma_path)
    return client.get_collection(
        name=settings.chroma_collection, embedding_function=embedding_function()
    )


# --- Search -------------------------------------------------------------------------------


def _search(collection, query: str, where: dict | None, k: int) -> list[Passage]:
    n_results = min(k, collection.count())
    if n_results <= 0:
        return []
    result = collection.query(
        query_texts=[query],
        n_results=n_results,
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    passages = [
        Passage(
            text=document,
            title=metadata["title"],
            url=metadata["url"],
            category=metadata["category"],
            chunk_id=metadata["chunk_id"],
            score=score_from_distance(distance),
        )
        for document, metadata, distance in zip(
            result["documents"][0], result["metadatas"][0], result["distances"][0]
        )
    ]
    return sorted(passages, key=lambda p: p.score, reverse=True)


def retrieve(query: str, category: str | None = None, k: int = 4, collection=None) -> list[Passage]:
    """The top-k passages for `query`, best first, filtered to `category` plus GENERAL.

    If the filter matches nothing, search the whole index instead.
    """
    collection = collection if collection is not None else default_collection()
    where = category_where(category)
    passages = _search(collection, query, where, k) if where else []
    if not passages:
        passages = _search(collection, query, None, k)
    return passages
