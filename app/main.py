from __future__ import annotations

import importlib.util
import os
import shutil
from pathlib import Path
from threading import Lock
from typing import Dict, List

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.rag import RAGService
from app.schemas import QueryRequest, QueryResponse, UploadResponse

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "data" / "uploads")))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md", ".text"}

app = FastAPI(title="AI Research Assistant RAG", version="2.0.0")

origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "*").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

if STATIC_DIR.exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR), name="assets")

_rag: RAGService | None = None
_rag_lock = Lock()
chat_memory: Dict[str, List[dict[str, str]]] = {}


def get_rag() -> RAGService:
    global _rag
    if _rag is None:
        with _rag_lock:
            if _rag is None:
                try:
                    _rag = RAGService()
                except Exception as exc:
                    raise HTTPException(status_code=503, detail=str(exc)) from exc
    return _rag


def _safe_session_id(value: str | None) -> str:
    raw = (value or "default").strip() or "default"
    return "".join(ch for ch in raw if ch.isalnum() or ch in "-_:." )[:120] or "default"


def _save_upload(upload: UploadFile) -> Path:
    safe_name = Path(upload.filename or "uploaded_file").name
    suffix = Path(safe_name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix or 'unknown'}'. Use PDF, TXT, MD, or TEXT.",
        )

    file_path = UPLOAD_DIR / safe_name
    with file_path.open("wb") as buffer:
        shutil.copyfileobj(upload.file, buffer)

    size_bytes = file_path.stat().st_size
    if size_bytes > MAX_UPLOAD_MB * 1024 * 1024:
        file_path.unlink(missing_ok=True)
        raise HTTPException(status_code=413, detail=f"Each file must be {MAX_UPLOAD_MB} MB or smaller.")
    return file_path


@app.get("/", include_in_schema=False)
def root():
    index = STATIC_DIR / "index.html"
    if index.exists():
        return FileResponse(index)
    return {"message": "AI Research Assistant RAG API is running", "docs": "/docs"}


@app.get("/health")
def health() -> dict:
    missing = [
        name
        for name, module in [("chromadb", "chromadb"), ("google-genai", "google.genai")]
        if importlib.util.find_spec(module) is None
    ]
    return {
        "status": "ok" if not missing else "dependency_error",
        "configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "missing_dependencies": missing,
        "generation_model": os.getenv("GENERATION_MODEL", "gemini-3.6-flash"),
        "embedding_model": os.getenv("EMBEDDING_MODEL", "gemini-embedding-001"),
    }


@app.get("/documents")
def documents() -> dict:
    return {"documents": get_rag().list_documents()}


@app.delete("/documents/{source}")
def delete_document(source: str):
    get_rag().delete_document(Path(source).name)
    (UPLOAD_DIR / Path(source).name).unlink(missing_ok=True)
    return {"message": f"Removed {Path(source).name}"}


@app.post("/upload", response_model=UploadResponse)
async def upload_files(files: list[UploadFile] = File(...)):
    if not files:
        raise HTTPException(status_code=400, detail="No files were selected.")

    rag = get_rag()
    results: list[dict] = []
    for upload in files:
        file_path: Path | None = None
        try:
            file_path = _save_upload(upload)
            results.append(rag.ingest_file(file_path, source_name=file_path.name))
        except HTTPException:
            raise
        except Exception as exc:
            if file_path is not None:
                file_path.unlink(missing_ok=True)
            raise HTTPException(status_code=500, detail=f"Failed to index {upload.filename}: {exc}") from exc
        finally:
            await upload.close()

    return UploadResponse(message="Files indexed successfully.", files=results)


@app.post("/query", response_model=QueryResponse)
def query_documents(payload: QueryRequest):
    session_id = _safe_session_id(payload.session_id)
    history = chat_memory.get(session_id, [])

    try:
        answer, sources = get_rag().answer(payload.question, history=history, top_k=payload.top_k)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Query failed: {exc}") from exc

    chat_memory.setdefault(session_id, [])
    chat_memory[session_id].append({"role": "user", "content": payload.question})
    chat_memory[session_id].append({"role": "assistant", "content": answer})
    # Bound memory growth for a prototype deployment.
    chat_memory[session_id] = chat_memory[session_id][-40:]

    return QueryResponse(answer=answer, sources=sources, session_id=session_id)


@app.get("/history/{session_id}")
def get_history(session_id: str):
    sid = _safe_session_id(session_id)
    return {"session_id": sid, "history": chat_memory.get(sid, [])}


@app.delete("/history/{session_id}")
def clear_history(session_id: str):
    sid = _safe_session_id(session_id)
    chat_memory.pop(sid, None)
    return JSONResponse({"message": f"History cleared for session {sid}"})
