from __future__ import annotations

import os
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import chromadb
import chromadb.utils.embedding_functions as embedding_functions
from dotenv import load_dotenv
from google import genai
from google.genai import types
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

load_dotenv()


@dataclass
class Chunk:
    id: str
    text: str
    metadata: dict


class RAGService:
    def __init__(self) -> None:
        self.generation_model = os.getenv("GENERATION_MODEL", "gemini-2.0-flash")
        self.embedding_model = os.getenv("EMBEDDING_MODEL", "gemini-embedding-2")
        self.chunk_size = int(os.getenv("CHUNK_SIZE", "1000"))
        self.chunk_overlap = int(os.getenv("CHUNK_OVERLAP", "200"))
        self.top_k = int(os.getenv("TOP_K", "4"))
        self.collection_name = os.getenv("COLLECTION_NAME", "ai_research_assistant")
        self.chroma_path = os.getenv("CHROMA_PATH", "./chroma_db")

        Path(self.chroma_path).mkdir(parents=True, exist_ok=True)

        # Chroma can use Google's embedding function directly when GEMINI_API_KEY is set.
        self.embedding_function = embedding_functions.GoogleGeminiEmbeddingFunction(
            model_name=self.embedding_model,
            task_type="RETRIEVAL_DOCUMENT",
        )

        self.chroma_client = chromadb.PersistentClient(path=self.chroma_path)
        self.collection = self.chroma_client.get_or_create_collection(
            name=self.collection_name,
            embedding_function=self.embedding_function,
        )

        self.ai = genai.Client()
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", " ", ""],
        )

    def _clean_text(self, text: str) -> str:
        text = re.sub(r"\x00", "", text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def extract_text(self, file_path: Path) -> str:
        suffix = file_path.suffix.lower()
        if suffix == ".pdf":
            reader = PdfReader(str(file_path))
            pages = []
            for page_num, page in enumerate(reader.pages, start=1):
                text = page.extract_text() or ""
                if text.strip():
                    pages.append(f"[Page {page_num}]\n{text}")
            return self._clean_text("\n\n".join(pages))

        if suffix in {".txt", ".md", ".text"}:
            return self._clean_text(file_path.read_text(encoding="utf-8", errors="ignore"))

        raise ValueError(f"Unsupported file type: {suffix}")

    def chunk_text(self, text: str) -> list[str]:
        return [chunk for chunk in self.splitter.split_text(text) if chunk.strip()]

    def ingest_file(self, file_path: Path, source_name: str | None = None) -> dict:
        text = self.extract_text(file_path)
        chunks = self.chunk_text(text)

        if not chunks:
            return {"file": file_path.name, "chunks": 0}

        source = source_name or file_path.name
        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict] = []

        for idx, chunk in enumerate(chunks):
            ids.append(f"{file_path.stem}-{uuid.uuid4().hex[:10]}-{idx}")
            documents.append(chunk)
            metadatas.append(
                {
                    "source": source,
                    "file_name": file_path.name,
                    "chunk_index": idx,
                }
            )

        self.collection.add(ids=ids, documents=documents, metadatas=metadatas)
        return {"file": file_path.name, "chunks": len(chunks)}

    def _format_context(self, documents: list[str], metadatas: list[dict]) -> str:
        sections = []
        for i, (doc, meta) in enumerate(zip(documents, metadatas), start=1):
            source = meta.get("source", meta.get("file_name", "unknown"))
            chunk_index = meta.get("chunk_index", i - 1)
            sections.append(f"[Source {i}: {source} | Chunk {chunk_index}]\n{doc}")
        return "\n\n".join(sections)

    def retrieve(self, question: str, top_k: int | None = None) -> tuple[str, list[dict]]:
        k = top_k or self.top_k
        result = self.collection.query(query_texts=[question], n_results=k)

        documents = result.get("documents", [[]])[0] or []
        metadatas = result.get("metadatas", [[]])[0] or []
        distances = result.get("distances", [[]])[0] or []

        sources: list[dict] = []
        for doc, meta, dist in zip(documents, metadatas, distances):
            sources.append(
                {
                    "source": meta.get("source", meta.get("file_name", "unknown")),
                    "file_name": meta.get("file_name", "unknown"),
                    "chunk_index": meta.get("chunk_index", 0),
                    "distance": dist,
                    "snippet": doc[:350],
                }
            )

        context = self._format_context(documents, metadatas)
        return context, sources

    def answer(self, question: str, history: list[dict] | None = None, top_k: int | None = None) -> tuple[str, list[dict]]:
        context, sources = self.retrieve(question, top_k=top_k)

        history_text = ""
        if history:
            formatted = []
            for item in history[-6:]:
                role = item.get("role", "user")
                content = item.get("content", "")
                formatted.append(f"{role.upper()}: {content}")
            history_text = "\n".join(formatted)

        system_instruction = (
            "You are a helpful document question-answering assistant. "
            "Use only the provided context to answer. If the context does not contain the answer, say you do not know. "
            "Be concise, factual, and cite the source labels you used."
        )

        prompt = f"""{system_instruction}

Conversation history:
{history_text if history_text else '[No prior history]'}

Retrieved context:
{context if context else '[No relevant context found]'}

Question: {question}

Answer in 5-8 lines max. Add a short "Sources:" line at the end listing the source labels you used."""

        response = self.ai.models.generate_content(
            model=self.generation_model,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=700,
            ),
        )

        answer = response.text or "No answer generated."
        return answer.strip(), sources
