
import pytest

from app.ingestion.chunker import chunk_text


def test_chunk_text():
    text = " ".join(
        [f"word{i}" for i in range(1000)]
    )

    chunks = chunk_text(
        text,
        chunk_size=100,
        overlap=20
    )

    assert len(chunks) > 1
    assert chunks[0].startswith("word0")


def test_invalid_chunk_size():
    with pytest.raises(ValueError):
        chunk_text("hello world", chunk_size=0)


def test_invalid_overlap():
    with pytest.raises(ValueError):
        chunk_text("hello world", chunk_size=100, overlap=100)
