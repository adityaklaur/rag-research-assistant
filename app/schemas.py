from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1)
    session_id: str | None = None
    top_k: int | None = None


class QueryResponse(BaseModel):
    answer: str
    sources: list[dict]
    session_id: str | None = None


class UploadResponse(BaseModel):
    message: str
    files: list[dict]
