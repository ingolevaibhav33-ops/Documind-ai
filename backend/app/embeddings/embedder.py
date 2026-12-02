
from collections import Counter
from hashlib import blake2b
from math import sqrt
import re

from sentence_transformers import SentenceTransformer  # type: ignore[reportMissingImports]
from functools import lru_cache

from app.core.config import settings


@lru_cache(maxsize=1)
def get_model():
    """Load the embedding model on first use, not during API startup."""
    return SentenceTransformer(settings.embedding_model)


def _local_hash_embedding(text: str) -> list[float]:
    """Offline 384D word and phrase hashing for the single-machine mode."""
    words = re.findall(r"[a-z0-9]+", text.casefold())
    features = words + [f"{left}_{right}" for left, right in zip(words, words[1:])]
    counts = Counter(features)
    vector = [0.0] * 384
    for feature, count in counts.items():
        digest = blake2b(feature.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "big")
        index = value % len(vector)
        sign = 1.0 if value & (1 << 63) else -1.0
        vector[index] += sign * (1.0 + (count - 1) ** 0.5)
    norm = sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def generate_embedding(text: str):
    if settings.embedding_model == "local-hash-384":
        return _local_hash_embedding(text)
    vector = get_model().encode(
        text,
        normalize_embeddings=True
    )

    return vector.tolist()


def generate_embeddings(texts: list[str]):
    if settings.embedding_model == "local-hash-384":
        return [_local_hash_embedding(text) for text in texts]
    vectors = get_model().encode(
        texts,
        normalize_embeddings=True,
        batch_size=32
    )

    return vectors.tolist()
