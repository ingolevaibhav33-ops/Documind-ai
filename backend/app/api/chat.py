
import logging

from fastapi import APIRouter, Depends, Header, HTTPException
from openai import (
    APIConnectionError,
    APIStatusError,
    AuthenticationError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
)
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.core.config import settings
from app.retrieval.retriever import retrieve_chunks
from app.generation.generator import generate_answer


router = APIRouter(prefix="/chat", tags=["Chat"])
logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


@router.post("/")
async def chat(
    request: ChatRequest,
    owner_id: str = Header(..., alias="X-User-ID"),
    db: Session = Depends(get_db)
):
    if not settings.nvidia_api_key or not settings.nvidia_model:
        raise HTTPException(
            status_code=503,
            detail="Chat is not configured. Set NVIDIA_API_KEY and NVIDIA_MODEL in the server environment.",
        )
    try:
        chunks = retrieve_chunks(
            db=db,
            question=request.question,
            owner_id=owner_id,
            top_k=5,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Document search is unavailable. Check the embedding model and database.",
        ) from exc

    if not chunks:
        return {
            "answer": "I couldn't find relevant information in your documents.",
            "citations": []
        }

    try:
        answer = await generate_answer(request.question, chunks)
    except AuthenticationError as exc:
        logger.warning("NVIDIA rejected the configured API key")
        raise HTTPException(
            status_code=502,
            detail="NVIDIA rejected NVIDIA_API_KEY. Replace it with an active NIM API key in .env and restart the app.",
        ) from exc
    except PermissionDeniedError as exc:
        logger.warning("NVIDIA denied access to the configured model")
        raise HTTPException(
            status_code=502,
            detail=f"The NVIDIA key cannot use model '{settings.nvidia_model}'. Choose a model enabled for this key.",
        ) from exc
    except NotFoundError as exc:
        logger.warning("NVIDIA could not find model %s", settings.nvidia_model)
        raise HTTPException(
            status_code=502,
            detail=f"NVIDIA could not find model '{settings.nvidia_model}'. Set NVIDIA_MODEL to a model ID from the NVIDIA NIM catalog.",
        ) from exc
    except RateLimitError as exc:
        logger.warning("NVIDIA rate or quota limit reached")
        raise HTTPException(
            status_code=503,
            detail="NVIDIA rate limit or quota reached. Check your NIM account and try again later.",
        ) from exc
    except APIConnectionError as exc:
        logger.warning("Could not connect to NVIDIA NIM: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="Could not reach NVIDIA NIM. Check internet access and NVIDIA_BASE_URL.",
        ) from exc
    except APIStatusError as exc:
        logger.warning("NVIDIA NIM returned HTTP %s", exc.status_code)
        raise HTTPException(
            status_code=502,
            detail=f"NVIDIA NIM returned HTTP {exc.status_code}. Check model availability and account status.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected answer generation error")
        raise HTTPException(
            status_code=502,
            detail="Answer generation failed. Check NVIDIA NIM configuration and availability.",
        ) from exc

    citations = [
        {
            "document": chunk.document.filename,
            "chunk_id": chunk.id,
            "page": chunk.metadata_json.get("page"),
            "content": chunk.content[:250]
        }
        for chunk in chunks
    ]

    return {
        "question": request.question,
        "answer": answer,
        "citations": citations
    }
