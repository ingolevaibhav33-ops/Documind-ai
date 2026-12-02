
def chunk_text(
    text: str,
    chunk_size: int = 500,
    overlap: int = 100
):
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "overlap must be non-negative and smaller than chunk_size"
        )

    words = text.split()
    chunks = []

    start = 0

    while start < len(words):
        end = start + chunk_size

        chunk = " ".join(words[start:end])

        if chunk.strip():
            chunks.append(chunk)

        start += chunk_size - overlap

    return chunks


def create_chunks(pages):
    results = []

    for page_data in pages:
        chunks = chunk_text(page_data["text"])

        for chunk in chunks:
            results.append({
                "content": chunk,
                "page": page_data["page"]
            })

    return results
