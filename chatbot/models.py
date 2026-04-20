from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(..., min_length=1, strip_whitespace=True)


class ChatResponse(BaseModel):
    answer: str | None
    confidence: float
    error: str | None
