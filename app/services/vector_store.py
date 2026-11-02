"""Vector store utilities for College AI Assistant.

Provides functions for embedding handling, similarity calculations, and hybrid scoring used
by the retrieval subsystem.
"""

import json
import math
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import KnowledgeChunk, KnowledgeDocument
from app.services.embedding import embed

# logger definition removed
TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "a", "about", "an", "and", "are", "as", "at", "be", "by", "college",
    "for", "from", "how", "i", "in", "is", "it", "me", "of", "on", "or",
    "please", "student", "students", "tell", "the", "to", "what", "when",
    "where", "which", "who", "with",
}


def _as_float_vector(value) -> list[float] | None:
    """Convert a stored embedding value to a list of floats.

    The embedding may be stored as JSON string, list, or ``None``.
    Returns ``None`` if the conversion fails or the resulting list is empty.
    """
    if value is None:
        return None
    if isinstance(value, str):
        value = json.loads(value)
    try:
        vector = [float(item) for item in value]
    except (TypeError, ValueError):
        return None
    return vector if vector else None


def _cosine_similarity(left: list[float], right: list[float]) -> float | None:
    """Calculate cosine similarity between two vectors.

    Args:
        left: First vector.
        right: Second vector.

    Returns:
        Cosine similarity in ``[0, 1]`` range, or ``None`` if vectors are empty or zero-length.
    """
    length = min(len(left), len(right))
    if length == 0:
        return None
    dot = sum(left[index] * right[index] for index in range(length))
    left_norm = math.sqrt(sum(value * value for value in left[:length]))
    right_norm = math.sqrt(sum(value * value for value in right[:length]))
    if left_norm == 0 or right_norm == 0:
        return None
    return dot / (left_norm * right_norm)


def _keywords(text: str) -> set[str]:
    """Extract meaningful keywords from a text string.

    Tokenizes the text, removes stopwords and short tokens, and normalises
    plural forms.
    """
    terms = set()
    for token in TOKEN_RE.findall(text.lower()):
        if token in STOPWORDS or len(token) <= 1:
            continue
        if len(token) > 3 and token.endswith("s"):
            token = token[:-1]
        terms.add(token)
    return terms


def _hybrid_score(query: str, text: str, vector_score: float) -> float:
    """Combine vector similarity with keyword overlap for hybrid scoring.

    Args:
        query: User query string.
        text: Document text.
        vector_score: Score from embedding similarity.

    Returns:
        A blended score between 0 and 1.
    """
    query_terms = _keywords(query)
    if not query_terms:
        return vector_score
    text_terms = _keywords(text)
    if not text_terms:
        return vector_score
    overlap = len(query_terms & text_terms) / len(query_terms)
    phrase_bonus = 0.08 if query.lower() in text.lower() else 0.0
    return min(1.0, (0.75 * vector_score) + (0.25 * overlap) + phrase_bonus)


def _unique_results(results: list[tuple[KnowledgeChunk, KnowledgeDocument, float]]) -> list[tuple[KnowledgeChunk, KnowledgeDocument, float]]:
    """Avoid spending retrieval slots on identical passages from duplicate uploads."""
    unique = []
    seen_text = set()
    for result in results:
        text = " ".join(result[0].text.split()).casefold()
        if text in seen_text:
            continue
        seen_text.add(text)
        unique.append(result)
    return unique


def similarity_search(db: Session, query: str, limit: int = 5) -> list[tuple[KnowledgeChunk, KnowledgeDocument, float]]:
    """Perform a hybrid similarity search over stored knowledge chunks.

    Retrieves the most relevant chunks based on a combination of vector
    similarity and keyword overlap.
    """
    if limit <= 0:
        return []
    query_vector = embed(query)

    if db.bind is not None and db.bind.dialect.name == "postgresql":
        distance = KnowledgeChunk.embedding.cosine_distance(query_vector).label("distance")
        candidate_limit = max(limit * 5, 25)
        rows = db.execute(
            select(KnowledgeChunk, KnowledgeDocument, distance)
            .join(KnowledgeDocument, KnowledgeDocument.id == KnowledgeChunk.document_id)
            .where(KnowledgeDocument.status.in_(["indexed", "processed"]))
            .order_by(distance)
            .limit(candidate_limit)
        ).all()
        results = [(chunk, document, _hybrid_score(query, chunk.text, 1 - float(dist))) for chunk, document, dist in rows if dist is not None]
        results.sort(key=lambda item: item[2], reverse=True)
        results = _unique_results(results)[:limit]
        # logger.info removed
        return results

    results = []
    for chunk in db.scalars(select(KnowledgeChunk)):
        document = db.get(KnowledgeDocument, chunk.document_id)
        if not document or document.status not in {"indexed", "processed"}:
            continue
        stored_vector = _as_float_vector(chunk.embedding)
        if stored_vector is None:
            # logger.warning removed
            continue
        score = _cosine_similarity(query_vector, stored_vector)
        if score is None:
            continue
        results.append((chunk, document, _hybrid_score(query, chunk.text, score)))
    results.sort(key=lambda item: item[2], reverse=True)
    top = _unique_results(results)[:limit]
    # logger.info removed
    return top
