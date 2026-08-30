from __future__ import annotations

import math
import os
import re
import uuid
from pathlib import Path
from typing import Any, Iterable

from pypdf import PdfReader


class RAGService:
    """Gemini + Chroma RAG service.

    Embeddings are generated explicitly with the current Google Gen AI SDK and
    passed to Chroma as vectors. This avoids Chroma's legacy Gemini embedding
    adapter and keeps the Google SDK version independent from Chroma.
    """

    def __init__(self) -> None:
        try:
            import chromadb
        except ImportError as exc:  # pragma: no cover - deployment dependency
            raise RuntimeError("chromadb is not installed. Run: pip install -r requirements.txt") from exc

        try:
            from google import genai
            from google.genai import types
        except ImportError as exc:  # pragma: no cover - deployment dependency
            raise RuntimeError("google-genai is not installed. Run: pip install -r requirements.txt") from exc

        self.api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured.")

        self.generation_model = os.getenv("GENERATION_MODEL", "gemini-3.6-flash")
        self.embedding_model = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
        self.embedding_dimensions = int(os.getenv("EMBEDDING_DIMENSIONS", "768"))
        self.chunk_size = int(os.getenv("CHUNK_SIZE", "1200"))
        self.chunk_overlap = int(os.getenv("CHUNK_OVERLAP", "200"))
        self.top_k = int(os.getenv("TOP_K", "4"))
        self.collection_name = os.getenv("COLLECTION_NAME", "ai_research_assistant")
        self.chroma_path = os.getenv("CHROMA_PATH", "./data/chroma_db")
        self.embedding_batch_size = int(os.getenv("EMBEDDING_BATCH_SIZE", "32"))

        if self.chunk_overlap >= self.chunk_size:
            raise RuntimeError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE.")

        Path(self.chroma_path).mkdir(parents=True, exist_ok=True)

        self._types = types
        self.ai = genai.Client(api_key=self.api_key)
        self.chroma_client = chromadb.PersistentClient(path=self.chroma_path)
        self.collection = self.chroma_client.get_or_create_collection(
            name=self.collection_name,
            embedding_function=None,
            metadata={"hnsw:space": "cosine"},
        )

    @staticmethod
    def _clean_text(text: str) -> str:
        text = re.sub(r"\x00", "", text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def extract_text(self, file_path: Path) -> str:
        suffix = file_path.suffix.lower()
        if suffix == ".pdf":
            reader = PdfReader(str(file_path))
            pages: list[str] = []
            for page_num, page in enumerate(reader.pages, start=1):
                text = page.extract_text() or ""
                if text.strip():
                    pages.append(f"[Page {page_num}]\n{text}")
            return self._clean_text("\n\n".join(pages))

        if suffix in {".txt", ".md", ".text"}:
            return self._clean_text(file_path.read_text(encoding="utf-8", errors="ignore"))

        raise ValueError(f"Unsupported file type: {suffix}. Use PDF, TXT, MD, or TEXT.")

    def chunk_text(self, text: str) -> list[str]:
        """Dependency-light recursive-ish character chunker with overlap."""
        if not text.strip():
            return []
        if len(text) <= self.chunk_size:
            return [text.strip()]

        chunks: list[str] = []
        start = 0
        n = len(text)
        while start < n:
            hard_end = min(start + self.chunk_size, n)
            end = hard_end
            if hard_end < n:
                search_start = min(start + max(self.chunk_size // 2, 1), hard_end)
                window = text[search_start:hard_end]
                candidates = [window.rfind("\n\n"), window.rfind("\n"), window.rfind(" ")]
                cut = max(candidates)
                if cut >= 0:
                    end = search_start + cut + 1

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            if end >= n:
                break
            next_start = max(end - self.chunk_overlap, start + 1)
            start = next_start
        return chunks

    @staticmethod
    def _normalize(vector: Iterable[float]) -> list[float]:
        values = [float(v) for v in vector]
        norm = math.sqrt(sum(v * v for v in values))
        if norm == 0:
            return values
        return [v / norm for v in values]

    def _embed_batch(self, texts: list[str], task_type: str) -> list[list[float]]:
        if not texts:
            return []
        config = self._types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=self.embedding_dimensions,
        )
        response = self.ai.models.embed_content(
            model=self.embedding_model,
            contents=texts,
            config=config,
        )
        embeddings = response.embeddings or []
        if len(embeddings) != len(texts):
            raise RuntimeError(
                f"Embedding service returned {len(embeddings)} vectors for {len(texts)} inputs."
            )
        vectors: list[list[float]] = []
        for embedding in embeddings:
            values = getattr(embedding, "values", None)
            if not values:
                raise RuntimeError("Embedding service returned an empty vector.")
            vectors.append(self._normalize(values))
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.embedding_batch_size):
            batch = texts[start : start + self.embedding_batch_size]
            vectors.extend(self._embed_batch(batch, "RETRIEVAL_DOCUMENT"))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self._embed_batch([text], "RETRIEVAL_QUERY")[0]

    def ingest_file(self, file_path: Path, source_name: str | None = None) -> dict[str, Any]:
        text = self.extract_text(file_path)
        chunks = self.chunk_text(text)
        if not chunks:
            raise ValueError("No extractable text was found in the uploaded file.")

        source = source_name or file_path.name
        embeddings = self.embed_documents(chunks)

        # Re-uploading a file replaces its old chunks instead of duplicating them.
        try:
            self.collection.delete(where={"source": source})
        except Exception:
            # Deleting a non-existing filter is harmless; keep ingestion resilient.
            pass

        ids: list[str] = []
        metadatas: list[dict[str, Any]] = []
        for idx, _chunk in enumerate(chunks):
            ids.append(f"{file_path.stem}-{uuid.uuid4().hex[:12]}-{idx}")
            metadatas.append(
                {
                    "source": source,
                    "file_name": file_path.name,
                    "chunk_index": idx,
                }
            )

        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=chunks,
            metadatas=metadatas,
        )
        return {"file": file_path.name, "chunks": len(chunks)}

    def list_documents(self) -> list[dict[str, Any]]:
        result = self.collection.get(include=["metadatas"])
        counts: dict[str, int] = {}
        for meta in result.get("metadatas") or []:
            if not meta:
                continue
            source = str(meta.get("source") or meta.get("file_name") or "unknown")
            counts[source] = counts.get(source, 0) + 1
        return [
            {"file": name, "chunks": count}
            for name, count in sorted(counts.items(), key=lambda item: item[0].lower())
        ]

    def delete_document(self, source: str) -> None:
        self.collection.delete(where={"source": source})

    @staticmethod
    def _format_context(documents: list[str], metadatas: list[dict[str, Any]]) -> str:
        sections: list[str] = []
        for i, (doc, meta) in enumerate(zip(documents, metadatas), start=1):
            source = meta.get("source", meta.get("file_name", "unknown"))
            chunk_index = meta.get("chunk_index", i - 1)
            sections.append(f"[Source {i}: {source} | Chunk {chunk_index}]\n{doc}")
        return "\n\n".join(sections)

    def retrieve(self, question: str, top_k: int | None = None) -> tuple[str, list[dict[str, Any]]]:
        k = max(1, min(top_k or self.top_k, 12))
        if self.collection.count() == 0:
            return "", []

        query_vector = self.embed_query(question)
        result = self.collection.query(
            query_embeddings=[query_vector],
            n_results=min(k, self.collection.count()),
            include=["documents", "metadatas", "distances"],
        )

        documents = (result.get("documents") or [[]])[0] or []
        metadatas = (result.get("metadatas") or [[]])[0] or []
        distances = (result.get("distances") or [[]])[0] or []

        sources: list[dict[str, Any]] = []
        for doc, meta, dist in zip(documents, metadatas, distances):
            meta = meta or {}
            sources.append(
                {
                    "source": meta.get("source", meta.get("file_name", "unknown")),
                    "file_name": meta.get("file_name", "unknown"),
                    "chunk_index": int(meta.get("chunk_index", 0)),
                    "distance": round(float(dist), 4),
                    "snippet": str(doc)[:350],
                }
            )

        context = self._format_context([str(x) for x in documents], metadatas)
        return context, sources

    def answer(
        self,
        question: str,
        history: list[dict[str, str]] | None = None,
        top_k: int | None = None,
    ) -> tuple[str, list[dict[str, Any]]]:
        context, sources = self.retrieve(question, top_k=top_k)
        if not context:
            return "No documents are indexed yet. Upload a PDF or text file first.", []

        history_text = ""
        if history:
            formatted: list[str] = []
            for item in history[-6:]:
                role = item.get("role", "user")
                content = item.get("content", "")
                formatted.append(f"{role.upper()}: {content}")
            history_text = "\n".join(formatted)

        prompt = f"""You are a document question-answering assistant.
Use only the retrieved context below. If the answer is not present, say that the uploaded documents do not provide enough information.
Be concise, factual, and cite source labels like [Source 1]. Do not invent sources.

Conversation history:
{history_text if history_text else '[No prior history]'}

Retrieved context:
{context}

Question: {question}

Answer:"""

        interaction = self.ai.interactions.create(
            model=self.generation_model,
            input=prompt,
            generation_config={
                "thinking_level": "low",
                "max_output_tokens": 900,
            },
        )
        answer = (interaction.output_text or "No answer generated.").strip()
        return answer, sources
