from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=5000)
    session_id: str | None = Field(default=None, max_length=120)
    top_k: int | None = Field(default=None, ge=1, le=12)


class QueryResponse(BaseModel):
    answer: str
    sources: list[dict]
    session_id: str


class UploadResponse(BaseModel):
    message: str
    files: list[dict]
