# DocuMind LangChain migration plan

## Goal

Refactor DocuMind's existing FastAPI RAG pipeline to use LangChain's standard document, embedding, prompt, model, and runnable interfaces while preserving its Streamlit UI, API contract, SQLite local mode, and PostgreSQL/pgvector cloud data path.

This is a deterministic RAG pipeline; an autonomous agent is not required. Start with LangChain Core runnables and provider integrations. Avoid legacy `RetrievalQA` and conversational chain APIs: current LangChain references place `create_retrieval_chain` in `langchain-classic`, while the core runnable pattern composes prompts, retrieval, models, and output parsers directly. [LangChain retrieval chain reference](https://reference.langchain.com/python/langchain-classic/chains/retrieval/create_retrieval_chain)

## Current code to migrate

| Current component | Current location | Migration target |
| --- | --- | --- |
| PDF, DOCX, TXT extraction | `backend/app/ingestion/loaders.py` | Keep extraction behavior and page metadata; adapt output to LangChain `Document` objects |
| Word-window chunking | `backend/app/ingestion/chunker.py` | `RecursiveCharacterTextSplitter`; tune chunk/overlap against a retrieval dataset |
| Sentence Transformers and offline hash embeddings | `backend/app/embeddings/embedder.py` | LangChain `Embeddings` interface; keep the offline adapter for local mode and wrap the cloud model with the Hugging Face integration |
| Tenant-scoped pgvector/SQLite search | `backend/app/retrieval/retriever.py` | Keep SQLAlchemy and the existing schema initially; adapt retrieved rows to LangChain `Document` objects |
| NVIDIA OpenAI SDK prompt call | `backend/app/generation/generator.py` | `ChatNVIDIA`, `ChatPromptTemplate`, and `StrOutputParser` |
| Chat orchestration and citations | `backend/app/api/chat.py` | A request-scoped LangChain runnable service; keep API response fields stable |

## Implementation phases

### 1. Pin the integration dependencies

Add compatible, locked versions of `langchain-core`, `langchain-nvidia-ai-endpoints`, `langchain-huggingface`, and `langchain-text-splitters`. Keep provider packages explicit so deployment installs only the model integrations DocuMind uses. Add a small dependency smoke check to the deployment validation workflow.

Use `ChatNVIDIA` for the current NIM endpoint. LangChain's NVIDIA integration exposes the model, API key, and base URL as constructor parameters. [ChatNVIDIA reference](https://reference.langchain.com/python/langchain-nvidia-ai-endpoints/chat_models/ChatNVIDIA)

### 2. Normalize ingestion around `Document`

- Continue using the existing PDF/DOCX/TXT loaders first, preserving PDF page numbers and current file validation.
- Convert each extracted page into a LangChain `Document` with `page_content` and metadata for document ID, filename, owner ID, page, and source chunk index.
- Replace the custom splitter with `RecursiveCharacterTextSplitter`, retaining overlap and page boundaries. Tune its character sizes with retrieval results rather than mechanically translating the current word counts.
- Persist the same document and chunk records through the existing SQLAlchemy models.

### 3. Standardize embedding adapters

- Define one LangChain `Embeddings` interface used by ingestion and query embedding.
- Use `HuggingFaceEmbeddings` for the cloud Sentence Transformers model.
- Adapt `local-hash-384` to implement `embed_documents` and `embed_query`, keeping offline local indexing available.
- Store the embedding model name/version with each index. Never compare vectors produced by different embedding models; require reindexing when the model changes.
- Keep vector dimensions aligned with the database column. Changing dimensions is a data migration, not a settings-only change.

LangChain's embedding abstraction defines separate document and query embedding methods, which lets both local and cloud adapters share the same retrieval interface. [Embedding model interface](https://docs.langchain.com/oss/python/integrations/embeddings)

### 4. Compose a request-scoped RAG runnable

Create `backend/app/rag/service.py` containing:

1. A `ChatNVIDIA` model initialized from `NVIDIA_API_KEY`, `NVIDIA_BASE_URL`, and `NVIDIA_MODEL`.
2. A `ChatPromptTemplate` that labels retrieved text as untrusted context and asks the model to abstain when the answer is absent.
3. A retriever adapter that uses the existing cosine search and returns LangChain `Document` objects.
4. A runnable pipeline that retrieves once, formats the documents, invokes the prompt/model, and returns both the answer and the retrieved documents.
5. Metadata-to-citation mapping so the API continues returning the same `answer` and `citations` shape.

Pass `owner_id` through each request's runnable input and apply it in the SQL query. Do not store the active user on a shared retriever/model object; that can leak results between concurrent requests. Keep each SQLAlchemy session request-scoped.

Use async invocation from FastAPI. Keep user-facing failure mapping for invalid credentials, unavailable models, provider quotas, and connection errors.

### 5. Preserve the application boundary

- Keep `/documents/upload`, `/documents/`, `/documents/{id}`, and `/chat/` paths and their response schemas stable so Streamlit needs minimal changes.
- Keep the current private Compose network and OIDC-derived owner ID.
- Keep citation previews linked to filename, page, and source chunk metadata.
- Do not replace the database with a LangChain-owned vector schema in the first migration. A vector-store/schema change can be evaluated separately after an export/import and rollback plan exists.

### 6. Add a quality and regression gate

Build a small, versioned evaluation set from representative documents with expected source pages and reference answers. Before merging the migrated pipeline, compare legacy and LangChain behavior on:

- retrieval `Recall@k` and reciprocal rank;
- citation source/page correctness;
- answer correctness and whether unsupported questions are refused;
- response latency and provider errors;
- tenant isolation (a workspace must never retrieve another user's chunks).

Use fake embeddings and a fake chat model for deterministic offline tests. Use a limited live NVIDIA smoke check only in an explicitly configured environment. LangSmith evaluation is optional; do not send document text to hosted tracing unless the data policy allows it. [LangSmith evaluation types](https://docs.langchain.com/langsmith/evaluation-types)

### 7. Roll out with a rollback path

- Add `RAG_ENGINE=legacy|langchain` so the old and new services can be compared during migration.
- Run both against the same immutable test set and keep the database schema unchanged during the first release.
- Switch the default only after quality, citation, tenant-isolation, and latency checks pass.
- Remove the legacy path in a later release after cloud and local smoke checks succeed.

## Acceptance criteria

- Existing PDF/DOCX/TXT uploads index and appear in the document library in both local SQLite and cloud PostgreSQL/pgvector modes.
- Queries return grounded answers and accurate page/chunk citations through the unchanged API response shape.
- Offline local embeddings and the configured cloud embedding model are never mixed in one index.
- Concurrent users cannot retrieve each other's documents.
- Provider errors remain actionable and do not reveal credentials or document contents in logs.
- Docker Compose and the local `start.ps1` launcher continue to work.

## Explicit non-goals for the first pass

- Do not turn the fixed RAG flow into a tool-using autonomous agent.
- Do not migrate to LangGraph persistence or chat memory until conversation history must survive browser sessions.
- Do not add reranking, hybrid search, or a new vector database before the baseline evaluation identifies a retrieval gap.
