---
name: local-run-chat
description: Set up and run the local "chat with my professional experience" prototype automatically. Use when the user asks to run locally, bootstrap the project, install dependencies, ingest journals, or launch Streamlit/FastAPI for this repository.
disable-model-invocation: true
---

# Local Run Chat

## What this skill does

Automates local startup for this project:
1. Creates `.venv` if missing.
2. Installs dependencies (`requirements.txt`, editable package install).
3. Runs ingestion (`python -m chat_experience.ingest`).
4. Starts both services:
   - Streamlit at `http://localhost:8501`
   - FastAPI at `http://localhost:8000`

## Run it

From repo root, execute:

```bash
python .cursor/skills/local-run-chat/scripts/run_local.py
```

## Preconditions

- `.env` must exist and include a valid `OPENAI_API_KEY`.
- `Work Journals/` must exist locally and remain gitignored.

If `.env` is missing, the script copies `.env.example` to `.env` and exits so credentials can be added.

## Notes

- Script sets `PYTHONPATH=src` and defaults `DATA_SOURCE=local` if not already set.
- Keep this skill project-scoped. Do not move it to internal Cursor skill directories.
