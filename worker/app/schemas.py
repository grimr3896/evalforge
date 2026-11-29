from pydantic import BaseModel, Field
from typing import Any

class Message(BaseModel):
    role: str = Field(pattern="^(system|user|assistant)$")
    content: str = Field(min_length=1, max_length=100_000)

class GenerateRequest(BaseModel):
    provider: str
    model: str | None = None
    messages: list[Message] = Field(min_length=1, max_length=100)
    temperature: float = Field(default=0.2, ge=0, le=2)
    max_tokens: int = Field(default=1024, ge=1, le=16_384)
    metadata: dict[str, Any] = Field(default_factory=dict)

class JudgeRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=30_000)
    response_a: str = Field(min_length=1, max_length=30_000)
    response_b: str = Field(min_length=1, max_length=30_000)
    rubric: str = Field(default="Judge accuracy, relevance, helpfulness, and safety.")
