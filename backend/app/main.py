
from contextlib import asynccontextmanager
from fastapi import FastAPI
from sqlalchemy import text

from app.db.database import engine, initialize_database
from app.api.documents import router as document_router
from app.api.chat import router as chat_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(
    title="DocuMind AI",
    description="Intelligent RAG Document Assistant",
    version="1.0.0",
    lifespan=lifespan
)

app.include_router(document_router)
app.include_router(chat_router)


@app.get("/")
def health():
    return {
        "status": "running",
        "service": "DocuMind AI"
    }


@app.get("/healthz", include_in_schema=False)
def healthz():
    return {"status": "ok"}


@app.get("/readyz", include_in_schema=False)
def readyz():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except Exception as exc:
        from fastapi import HTTPException

        raise HTTPException(status_code=503, detail="Database unavailable") from exc
