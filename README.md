# AI Research Assistant RAG — Deployment-Ready Build

This is a corrected single-service FastAPI + ChromaDB + Gemini RAG application. The frontend is served directly by FastAPI, so deployment no longer requires a separate React/Vite service.

## What was fixed

- Connected the UI to real upload, indexing, document-list, chat, source, delete, and history APIs.
- Replaced the obsolete `gemini-2.0-flash` default with `gemini-2.5-flash`.
- Replaced Chroma's legacy Gemini embedding adapter with direct `google-genai` embeddings passed explicitly to Chroma.
- Uses `gemini-embedding-001` with `RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY` task types and normalized 768-dimensional vectors.
- Re-uploading the same file replaces old chunks instead of duplicating them.
- Added dependency checks, safer filename handling, file-size/type validation, bounded chat memory, document removal, and clearer API errors.
- Added a root `.gitignore`; real `.env`, uploaded documents, and the local vector database are excluded from source control.
- Added Docker, Docker Compose, Railway, and Render deployment configuration.

> **Important:** the original bundled Chroma database should not be reused after changing embedding models/dimensions. Re-upload and re-index the source documents.

## Local run (recommended: Docker)

1. Copy environment settings:
   ```bash
   cp .env.example .env
   ```
2. Put your real Gemini API key in `.env`:
   ```env
   GEMINI_API_KEY=your_real_key
   ```
3. Start the app:
   ```bash
   docker compose up --build
   ```
4. Open:
   ```text
   http://localhost:8000
   ```

## Local run without Docker

Python 3.12 is the tested deployment target.

```bash
python3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env
# set GEMINI_API_KEY in .env
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`.

## API

- `GET /health` — dependency/configuration status
- `GET /documents` — indexed document list
- `POST /upload` — upload/index PDF or text files
- `POST /query` — grounded RAG query
- `GET /history/{session_id}` — chat history
- `DELETE /history/{session_id}` — clear chat history
- `DELETE /documents/{source}` — remove a document from Chroma and local uploads
- `GET /docs` — FastAPI Swagger docs

## Railway deployment

1. Push this folder to GitHub.
2. In Railway, create a service from the GitHub repo. The included `Dockerfile` and `railway.json` are detected automatically.
3. Add the environment variable `GEMINI_API_KEY`.
4. Add a Railway Volume and mount it at `/app/data` so Chroma and uploaded files survive redeploys.
5. Generate a public domain in Railway Networking.

## Render deployment

The included `render.yaml` defines a Docker web service and a persistent disk at `/app/data`.

1. Push this folder to GitHub.
2. Create a Render Blueprint from the repository.
3. Enter `GEMINI_API_KEY` when Render asks for the unsynced secret.
4. Deploy.

Render's persistent disks are a paid feature. Without persistent storage, uploaded files and Chroma data are lost when the service restarts/redeploys.

## Security notes

- Never commit `.env` or an API key. The corrected package intentionally contains **no real Gemini key**.
- If the original API key from the uploaded project was ever committed to GitHub or shared publicly, revoke it and create a new key.
- For public production use, add authentication and per-user document isolation; this prototype uses one shared collection.
