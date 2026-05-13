from __future__ import annotations

import shutil
from pathlib import Path
from typing import Dict, List

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

from app.rag import RAGService
from app.schemas import QueryRequest, QueryResponse, UploadResponse

load_dotenv()

app = FastAPI(title="AI Research Assistant RAG", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("./uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

rag = RAGService()
chat_memory: Dict[str, List[dict]] = {}


def _save_and_ingest(upload: UploadFile) -> dict:
    safe_name = Path(upload.filename or "uploaded_file").name
    file_path = UPLOAD_DIR / safe_name

    with file_path.open("wb") as buffer:
        shutil.copyfileobj(upload.file, buffer)

    result = rag.ingest_file(file_path, source_name=safe_name)
    return result


@app.get("/")
def root() -> dict:
    return {
        "message": "AI Research Assistant RAG API is running",
        "endpoints": [
            "/upload",
            "/query",
            "/health",
            "/history/{session_id}",
        ],
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/upload", response_model=UploadResponse)
async def upload_files(files: list[UploadFile] = File(...)):
    results = []

    for upload in files:
        result = _save_and_ingest(upload)
        results.append(result)
        upload.file.close()

    return UploadResponse(
        message="Files indexed successfully.",
        files=results,
    )


@app.post("/query", response_model=QueryResponse)
def query_documents(payload: QueryRequest):
    session_id = payload.session_id or "default"

    history = chat_memory.get(session_id, [])

    answer, sources = rag.answer(
        payload.question,
        history=history,
        top_k=payload.top_k,
    )

    chat_memory.setdefault(session_id, [])

    chat_memory[session_id].append(
        {
            "role": "user",
            "content": payload.question,
        }
    )

    chat_memory[session_id].append(
        {
            "role": "assistant",
            "content": answer,
        }
    )

    return QueryResponse(
        answer=answer,
        sources=sources,
        session_id=session_id,
    )


@app.get("/history/{session_id}")
def get_history(session_id: str):
    return {
        "session_id": session_id,
        "history": chat_memory.get(session_id, []),
    }


@app.delete("/history/{session_id}")
def clear_history(session_id: str):
    chat_memory.pop(session_id, None)

    return JSONResponse(
        {
            "message": f"History cleared for session {session_id}"
        }
    )