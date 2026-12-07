from typing import Any

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)


class AskResponse(BaseModel):
    intent: str
    answer: str
    items: list[Any] = []
    sources: list[str] = []
    disclaimer: str
