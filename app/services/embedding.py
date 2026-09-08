from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.core.config import get_settings


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
	return SentenceTransformer(get_settings().embedding_model)


def embed(text: str) -> list[float]:
	vector = get_embedding_model().encode(text, normalize_embeddings=True, convert_to_numpy=True)
	return vector.tolist()