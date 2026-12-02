"""Validated request and response schemas for the assistant chat endpoint."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class AssistantContextMessage(BaseModel):
    """One bounded, untrusted message supplied as optional chat context."""

    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1_000)

    @field_validator("content")
    @classmethod
    def strip_content(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Context message cannot be empty.")
        return cleaned


class AssistantChatRequest(BaseModel):
    """Request body for one read-only assistant turn."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=2_000)
    context: list[AssistantContextMessage] = Field(default_factory=list, max_length=8)

    @field_validator("message")
    @classmethod
    def strip_message(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        return cleaned

    @model_validator(mode="after")
    def validate_context_size(self) -> "AssistantChatRequest":
        context_size = sum(len(item.content) for item in self.context)
        if context_size > 6_000:
            raise ValueError("Conversation context exceeds the allowed size.")
        return self


class AssistantChatResponse(BaseModel):
    """Stable API response for assistant chat."""

    answer: str
    tools_used: list[str]
