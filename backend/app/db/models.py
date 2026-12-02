
from sqlalchemy import (
    String, Integer, Text, ForeignKey,
    DateTime, JSON
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func
from sqlalchemy.types import UserDefinedType
from sqlalchemy.types import TypeDecorator

try:
    from pgvector.sqlalchemy import Vector  # type: ignore[import-not-found]
except ImportError:
    class Vector(UserDefinedType):
        """Fallback type used until the pgvector package is installed."""

        def __init__(self, dimensions: int):
            self.dimensions = dimensions

        def get_col_spec(self, **kwargs) -> str:
            return f"vector({self.dimensions})"


class EmbeddingVector(TypeDecorator):
    """Use pgvector in production and JSON-backed vectors for local SQLite."""

    impl = JSON
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(384))
        return dialect.type_descriptor(JSON())

from app.db.database import Base


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(
        primary_key=True
    )

    owner_id: Mapped[str] = mapped_column(
        String(100), index=True
    )

    filename: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(20))

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    chunks = relationship(
        "Chunk",
        back_populates="document",
        cascade="all, delete-orphan"
    )


class Chunk(Base):
    __tablename__ = "chunks"

    id: Mapped[int] = mapped_column(primary_key=True)

    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        index=True
    )

    owner_id: Mapped[str] = mapped_column(
        String(100), index=True
    )

    content: Mapped[str] = mapped_column(Text)

    chunk_index: Mapped[int] = mapped_column(Integer)

    metadata_json: Mapped[dict] = mapped_column(
        JSON,
        default=dict
    )

    embedding = mapped_column(EmbeddingVector())

    document = relationship(
        "Document",
        back_populates="chunks"
    )
