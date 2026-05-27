# Chat With My Professional Experience

Hybrid RAG chatbot that answers:
- Raymond-specific experience questions from filtered private work journals
- General technical questions from the LLM's own knowledge

## Privacy-First Rules

- `Work Journals/` is ignored by git and must never be committed.
- Ingestion filters out disallowed content before vectorization:
  - negative/emotionally charged sentiment about employers/managers/coworkers
  - private/sensitive/confidential information (PII, client details, internal codenames, non-public business info)
  - personal venting content
- Runtime guardrails prevent opinion-seeking answers and enforce neutral fallback:
  - `I don't have specific information about that in my work history, but here is what I can tell you about related topics...`

## Project Structure

- `src/chat_experience/config.py` - environment-driven configuration
- `src/chat_experience/loaders/local_loader.py` - local file loader (`.txt`, `.md`, `.pdf`)
- `src/chat_experience/loaders/s3_loader.py` - S3 loader for production data source
- `src/chat_experience/filtering.py` - keyword blacklist + optional LLM filter
- `src/chat_experience/ingest.py` - ingestion pipeline (load -> filter -> chunk -> embed -> store)
- `src/chat_experience/vector_store.py` - Chroma setup
- `src/chat_experience/chat_service.py` - hybrid answering (notes + general knowledge) + safety guardrails
- `src/chat_experience/api.py` - FastAPI endpoint with HTTP Basic Auth
- `streamlit_app.py` - local chat UI

## Local Setup

1. Create and activate virtualenv.
2. Install dependencies:
   - `pip install -r requirements.txt`
   - `pip install -e .`
3. Copy `.env.example` to `.env` and fill values:
   - `OPENAI_API_KEY`
   - `DATA_SOURCE=local`
   - `LOCAL_JOURNALS_DIR=Work Journals`
4. Confirm your private files are in `Work Journals/`.

## Run Ingestion (Local)

```bash
python -m chat_experience.ingest
```

This builds local Chroma vectors in `chroma_db/`.

Ingestion now logs progress while running and persists vectors in batches so partial progress is saved on long runs.

## Run Chat UI (Streamlit)

```bash
streamlit run streamlit_app.py
```

## Run API (FastAPI)

```bash
uvicorn chat_experience.api:app --reload
```

Use `POST /chat` with HTTP Basic Auth credentials from `.env`.

## Content Filtering Design

Filtering uses a layered approach:

1. **Ingest-time keyword blocklist** catches obvious PII/sensitive markers (SSN, PIP, confidential, etc.).
2. **Optional LLM classifier** (`ENABLE_LLM_FILTER=true`) can add stricter ingest filtering.
3. **Answer-time prompt guardrails** prevent negative commentary, naming managers/coworkers, and leaking sensitive details—even if retrieved notes contain them.
4. Source text is chunked first, then each chunk is filtered.
5. Only allowed chunks are embedded and stored.
6. Embedding writes are batched with periodic disk persists to reduce loss from mid-run failures.

Useful ingestion environment variables:
- `INGESTION_BATCH_SIZE` (default `100`) controls batch write size.
- `INGESTION_LOG_EVERY` (default `50`) controls how often filtering progress is logged.
- `INGESTION_RESET_COLLECTION` (default `true`) controls whether collection is wiped before a new run.

Chunk IDs are deterministic (source + start offset + content hash), so when `INGESTION_RESET_COLLECTION=false`, reruns upsert existing chunks instead of creating duplicates.

If a question is personal-experience focused and retrieval has no safe relevant context, the assistant starts with the fallback message and then gives helpful general guidance.

## AWS Production Plan

### Recommended Architecture

- **Private source documents**: S3 bucket (private, encrypted with SSE-KMS)
- **Ingestion runtime**: ECS Fargate scheduled task (or Lambda for small batches)
- **Vector DB**: RDS PostgreSQL + pgvector (or Pinecone)
- **API backend**: ECS Fargate (FastAPI) behind ALB
- **Frontend**: S3 static host + CloudFront (if migrating from Streamlit to React)
- **Secrets**: AWS Secrets Manager (OpenAI key, auth values)
- **Auth**: Cognito (preferred) or API gateway authorizer

### Config Changes for S3 Source

- Set `DATA_SOURCE=s3`
- Set `S3_BUCKET_NAME` and optional `S3_PREFIX`
- Keep all journal files out of repository; upload only to private S3

## Security Checklist

- [ ] `Work Journals/` remains in `.gitignore`
- [ ] OpenAI/API keys stored only in `.env` (local) or Secrets Manager (AWS)
- [ ] API protected with auth (Basic for prototype, Cognito/JWT for production)
- [ ] Transport encrypted (HTTPS)
- [ ] S3 bucket private, no public ACLs

## Disclaimer Used by the Chatbot

> This chatbot is trained on my professional work journals. Answers are generated from my notes and may not be exhaustive. My full resume and LinkedIn profile contain additional details.