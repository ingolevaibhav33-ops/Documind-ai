
from pathlib import Path
from uuid import uuid4

from fastapi import (
    APIRouter, UploadFile, File,
    Depends, HTTPException, Header
)
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.database import get_db
from app.db.models import Document, Chunk
from app.ingestion.loaders import load_document
from app.ingestion.chunker import create_chunks
from app.embeddings.embedder import generate_embeddings


router = APIRouter(prefix="/documents", tags=["Documents"])

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_FILE_SIZE = 10 * 1024 * 1024


@router.get("/")
def list_documents(
    owner_id: str = Header(..., alias="X-User-ID"),
    db: Session = Depends(get_db),
):
    documents = (
        db.query(Document)
        .filter(Document.owner_id == owner_id)
        .order_by(Document.created_at.desc())
        .all()
    )
    return [
        {
            "id": document.id,
            "filename": document.filename,
            "file_type": document.file_type,
            "created_at": document.created_at,
            "chunks": len(document.chunks),
        }
        for document in documents
    ]


@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    owner_id: str = Header(..., alias="X-User-ID"),
    db: Session = Depends(get_db),
):
    document = (
        db.query(Document)
        .filter(Document.id == document_id, Document.owner_id == owner_id)
        .first()
    )
    if document is None:
        raise HTTPException(404, "Document not found")
    db.delete(document)
    db.commit()
    return {"message": "Document deleted", "document_id": document_id}


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    owner_id: str = Header(..., alias="X-User-ID"),
    db: Session = Depends(get_db)
):
    original_name = Path(file.filename or "document").name
    extension = Path(original_name).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Unsupported file format")

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid4().hex}{extension}"
    path = upload_dir / stored_name

    size = 0

    try:
        with path.open("wb") as output:
            while content := await file.read(1024 * 1024):
                size += len(content)

                if size > MAX_FILE_SIZE:
                    raise HTTPException(413, "File too large")

                output.write(content)

        if size == 0:
            raise HTTPException(400, "Empty file")

        pages = load_document(str(path))
        chunks = create_chunks(pages)

        if not chunks:
            raise HTTPException(422, "No extractable text found")

        vectors = generate_embeddings([
            item["content"] for item in chunks
        ])

        document = Document(
            owner_id=owner_id,
            filename=original_name,
            file_type=extension
        )

        db.add(document)
        db.flush()

        for index, (item, vector) in enumerate(
            zip(chunks, vectors)
        ):
            db.add(
                Chunk(
                    document_id=document.id,
                    owner_id=owner_id,
                    content=item["content"],
                    chunk_index=index,
                    metadata_json={
                        "page": item["page"]
                    },
                    embedding=vector
                )
            )

        db.commit()

        return {
            "message": "Document indexed successfully",
            "document_id": document.id,
            "filename": document.filename,
            "chunks_created": len(chunks)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Document processing failed"
        ) from exc

    finally:
        await file.close()
        if path.exists():
            path.unlink()
