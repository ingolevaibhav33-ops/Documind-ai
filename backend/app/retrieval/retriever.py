
from sqlalchemy import select

from app.db.models import Chunk
from app.embeddings.embedder import generate_embedding
from math import sqrt


def retrieve_chunks(
    db,
    question: str,
    owner_id: str,
    top_k: int = 5
):
    query_vector = generate_embedding(question)

    statement = select(Chunk).where(Chunk.owner_id == owner_id)
    if db.bind.dialect.name == "postgresql":
        statement = statement.order_by(
            Chunk.embedding.cosine_distance(query_vector)
        ).limit(top_k)
        return db.execute(statement).scalars().all()

    # Local SQLite mode keeps vectors in JSON and ranks in-process. The cloud
    # Compose path uses pgvector's indexed cosine distance above.
    candidates = db.execute(statement).scalars().all()
    query_norm = sqrt(sum(value * value for value in query_vector)) or 1.0

    def cosine_distance(chunk):
        vector = chunk.embedding or []
        denominator = query_norm * (sqrt(sum(value * value for value in vector)) or 1.0)
        similarity = sum(left * right for left, right in zip(query_vector, vector)) / denominator
        return 1.0 - similarity

    return sorted(candidates, key=cosine_distance)[:top_k]
