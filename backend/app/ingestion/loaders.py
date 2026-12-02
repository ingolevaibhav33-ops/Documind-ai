
from pathlib import Path
import fitz  # type: ignore
from docx import Document as DocxDocument  # type: ignore


def load_pdf(path: str):
    results = []

    pdf = fitz.open(path)

    for page_number, page in enumerate(pdf):
        text = page.get_text("text")

        if text.strip():
            results.append({
                "text": text,
                "page": page_number + 1
            })

    return results


def load_docx(path: str):
    document = DocxDocument(path)

    text = "\n".join(
        paragraph.text
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    )

    return [{
        "text": text,
        "page": None
    }]


def load_txt(path: str):
    text = Path(path).read_text(
        encoding="utf-8"
    )

    return [{
        "text": text,
        "page": None
    }]


def load_document(path: str):
    extension = Path(path).suffix.lower()

    if extension == ".pdf":
        return load_pdf(path)

    if extension == ".docx":
        return load_docx(path)

    if extension == ".txt":
        return load_txt(path)

    raise ValueError("Unsupported document format")
