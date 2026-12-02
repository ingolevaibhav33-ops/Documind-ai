<<<<<<< HEAD
# Documind-ai
=======
# DocuMind AI

DocuMind is a source-grounded RAG application for PDF, DOCX and TXT files. It extracts and chunks documents, embeds passages with Sentence Transformers, stores vectors in PostgreSQL/pgvector, retrieves the closest passages and asks an NVIDIA NIM chat model to answer with source references.

## Features

- Streamlit chat UI with document upload, library, delete, chat history and passage citations.
- FastAPI service with OpenAPI docs, liveness/readiness endpoints and tenant-scoped document operations.
- Optional local workspace mode and OIDC sign-in with identity-derived document ownership in the cloud Compose override.
- PostgreSQL 17 with pgvector, persistent database and upload volumes.
- Docker Compose stack for one-command local operation or a single cloud VM.
- Upload size limit (10 MB), extension validation, generated storage names and temporary upload cleanup.

## Run locally

Requirements: Docker Desktop (Windows/macOS) or Docker Engine with the Compose plugin (Linux), plus an NVIDIA API key. The first build downloads Python packages and the embedding model, so it needs internet access and several GB of free disk space.

1. Copy `.env.example` to `.env`.
2. Set `NVIDIA_API_KEY` to your NVIDIA NIM key. Keep `DB_PASSWORD` alphanumeric to avoid URL-encoding problems in `DATABASE_URL`.
3. Run `docker compose up --build -d` from this directory.
4. Open <http://localhost:8501>. API docs are at <http://localhost:8000/docs> only when running the API directly; the Compose API is intentionally private to the Docker network.
5. Follow logs with `docker compose logs -f api frontend`. Stop with `docker compose down`; data remains in Docker volumes. Use `docker compose down -v` only when you intend to permanently delete the indexed documents and uploads.

For a lightweight single-computer run without Docker, execute `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1`. It uses local SQLite and offline 384D word/phrase hashing embeddings at `http://localhost:8502`, so indexing does not need a Hugging Face download. Use the Compose setup for the production-style PostgreSQL/pgvector path at `http://localhost:8501`, which uses the configured Sentence Transformers model. Both modes need the NVIDIA key and model setting for answer generation.

## Deploy to a cloud VM

The included Compose stack is suitable for a small Linux VM with Docker Compose. It is a deployable single-host setup, not a managed cloud deployment.

1. Provision a VM with enough memory and disk for the embedding model, PostgreSQL and document data. Install Docker Engine and the Compose plugin. Register an OIDC application with your identity provider and allow the exact HTTPS callback URL ending in `/oauth2callback`.
2. Copy/clone this project to the VM. Create `.env` there with a strong alphanumeric `DB_PASSWORD`, your NVIDIA key and enabled model, and an optional `APP_PORT` (default `8501`). Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`; fill in the public redirect URL and OIDC client credentials. Keep both files out of source control.
3. Start with `docker compose -f docker-compose.yml -f docker-compose.cloud.yml up --build -d`; check `docker compose -f docker-compose.yml -f docker-compose.cloud.yml ps` and `logs -f`.
4. Put a TLS reverse proxy or an identity-aware access gateway in front of port 8501. Allow inbound public traffic only to the proxy's HTTPS port. Do not publish PostgreSQL or the API port to the public network. Restrict access to trusted users because workspace IDs are isolation labels, not login credentials.
5. Back up the PostgreSQL volume, monitor disk usage and API errors, and rotate the NVIDIA and OIDC credentials through the host's secret manager. For multiple replicas or higher availability, move PostgreSQL and uploaded files to managed persistent services and add centralized observability and rate limits.

Updates: `git pull` (or copy the new release), then repeat the same two-file Compose command. The current schema is initialized with SQLAlchemy `create_all`; add and run Alembic migrations before shipping schema changes.

## Configuration

| Variable | Purpose | Default |
| --- | --- | --- |
| `NVIDIA_API_KEY` | NVIDIA NIM API credential | empty (uploads work; chat returns a setup error) |
| `NVIDIA_BASE_URL` | OpenAI-compatible NVIDIA endpoint | `https://integrate.api.nvidia.com/v1` |
| `NVIDIA_MODEL` | Chat model identifier enabled for your key | required for chat |
| `EMBEDDING_MODEL` | Sentence Transformers model (384 dimensions expected) | `sentence-transformers/all-MiniLM-L6-v2` |
| `DB_PASSWORD` | PostgreSQL password used by Compose | required |
| `APP_PORT` | Host port for Streamlit | `8501` |

For a non-default embedding model, use a model that outputs 384 values or update the pgvector column dimension and migrate the database.

## Architecture

```text
Browser -> Streamlit frontend -> FastAPI -> PostgreSQL + pgvector
                                      |-> Sentence Transformers
                                      `-> NVIDIA NIM chat completions
```

The frontend talks to the API over the private Compose network. Local mode scopes documents to a random workspace identifier retained in the URL. The cloud Compose override requires OIDC sign-in and derives the owner ID from the provider's verified subject claim. SQLite mode is for one local user; Compose uses pgvector for vector search.

When a user asks a question, retrieved document excerpts and the question are sent to the configured NVIDIA NIM endpoint to generate the answer. Do not upload sensitive documents unless that data flow is approved for your NIM account and deployment.

## Evaluation and engineering notes

`evaluation/questions.json` and `evaluation/evaluate.py` are the starting point for measuring retrieval and answer quality. A strong production evaluation should record retrieval recall/MRR, citation correctness, groundedness, latency and token cost on a versioned test set. The default pipeline is intentionally small: synchronous ingestion, fixed word-window chunking and top-5 cosine retrieval. Larger workloads should move ingestion to a background queue and add observability, rate limits, retention controls and database migrations.

## API

- `GET /healthz`: process liveness.
- `GET /readyz`: database readiness.
- `GET /docs`: interactive OpenAPI documentation.
- `GET /documents/`, `POST /documents/upload`, `DELETE /documents/{id}`: workspace-scoped library operations (`X-User-ID`).
- `POST /chat/`: retrieve relevant passages and generate an answer (`X-User-ID`).
>>>>>>> e19b87b (Prepare DocuMind RAG application)
