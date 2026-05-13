# AI Research Assistant RAG

A working FastAPI + ChromaDB + Gemini Retrieval-Augmented Generation backend for PDF/text documents.

## Features
- Upload PDF and text files
- Recursive chunking with overlap
- Gemini embeddings stored in ChromaDB
- Semantic retrieval
- Gemini response generation with retrieved context
- Simple multi-turn history by session ID

## Setup
1. Create a virtual environment.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create a `.env` file from `.env.example`.
4. Add your `GEMINI_API_KEY`.

## Run
```bash
uvicorn app.main:app --reload
```

## Example query
```bash
curl -X POST "http://127.0.0.1:8000/query" \
  -H "Content-Type: application/json" \
  -d '{"question":"What is this document about?","session_id":"demo"}'
```

## Example upload
```bash
curl -X POST "http://127.0.0.1:8000/upload" \
  -F "files=@sample.pdf" \
  -F "files=@notes.txt"
```
